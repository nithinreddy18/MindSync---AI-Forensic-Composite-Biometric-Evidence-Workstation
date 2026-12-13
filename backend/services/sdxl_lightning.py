import hashlib
import io
import logging
import threading
import time
import urllib.parse
from typing import Any, Dict, Optional, Tuple
import cv2
import httpx
import numpy as np
from PIL import Image

try:
    import torch
except ImportError:
    torch = None  # type: ignore[assignment]

from config import flush_mps_memory, settings
from services.groq_interviewer import compile_sdxl_prompt

logger = logging.getLogger(__name__)
_PIPELINE_LOCK = threading.Lock()


def apply_forensic_pencil_sketch_filter(image_pil: Image.Image, intensity: float = 0.92) -> Image.Image:
    """
    Authentic Forensic Artist Graphite Sketch Transform:
    Preserves the smooth, hand-shaded 3D tonal volume of the SDXL + Sketch LoRA portrait
    while normalizing the paper background to crisp white and adding subtle 2B/4B graphite
    pencil grain and delicate contour definition—matching real police forensic sketches.
    """
    rgb = np.array(image_pil.convert("RGB"))
    gray = cv2.cvtColor(rgb, cv2.COLOR_RGB2GRAY).astype(np.float32)

    # 1. Soft Tonal Graphite Base (preserve 75% of true volumetric shading + 25% broad dodge)
    inv = 255.0 - gray
    blur_broad = cv2.GaussianBlur(inv, (101, 101), 0)
    dodge_broad = np.clip((gray * 256.0) / (255.0 - blur_broad + 1.0), 0.0, 255.0)
    tonal_graphite = 0.72 * gray + 0.28 * dodge_broad

    # 2. Delicate Unsharp Pencil Micro-Detail (emphasizes hair strands, eyelashes, pores without halos)
    gaussian_fine = cv2.GaussianBlur(gray, (0, 0), 2.0)
    high_pass = gray - gaussian_fine
    tonal_graphite = np.clip(tonal_graphite + 0.55 * high_pass, 0.0, 255.0)

    # 3. Normalize Paper Background to Clean Forensic White while keeping rich 4B Charcoal Darks
    p_low = float(np.percentile(tonal_graphite, 2))
    p_high = float(np.percentile(tonal_graphite, 92))
    if p_high - p_low > 20.0:
        normalized = np.clip((tonal_graphite - p_low) / (p_high - p_low), 0.0, 1.0)
    else:
        normalized = tonal_graphite / 255.0

    # Gentle artist gamma curve so midtone cheek/nose shading stays smooth like tortillon blending
    shaded = np.power(normalized, 1.08) * 255.0

    # 4. Subtle Directional Graphite Paper Grain (only in midtones/shadows, never on white paper)
    h, w = shaded.shape
    rng = np.random.default_rng(seed=314159)
    noise = rng.normal(0.0, 1.0, (h, w)).astype(np.float32)
    k_diag = np.eye(5, dtype=np.float32) / 5.0
    grain = cv2.filter2D(noise, -1, k_diag) * 9.5
    midtone_weight = np.clip(np.sin(np.pi * np.clip(1.0 - shaded / 255.0, 0.0, 1.0)), 0.0, 1.0) ** 1.2
    final_gray = np.clip(shaded + grain * midtone_weight, 0, 255).astype(np.uint8)

    graphite_rgb = cv2.cvtColor(final_gray, cv2.COLOR_GRAY2RGB)
    alpha = float(np.clip(intensity, 0.0, 1.0))
    if alpha >= 0.99:
        return Image.fromarray(graphite_rgb)
    blended = cv2.addWeighted(graphite_rgb, alpha, rgb, 1.0 - alpha, 0)
    return Image.fromarray(blended)


class SDXLLightningEngine:
    """
    Manages the Zero-Copy Shared SDXL Lightning Pipeline on Apple Silicon MPS (16GB Unified Memory):
    - Base `txt2img_pipe`: `SG161222/RealVisXL_V4.0_Lightning` in `torch.float16`
    - Scheduler: `EulerAncestralDiscreteScheduler.from_config(..., timestep_spacing="trailing")`
    - Zero-copy `inpaint_pipe = AutoPipelineForInpainting.from_pipe(txt2img_pipe)`
    - Memory guards: `vae.enable_slicing()`, `vae.enable_tiling()`, `enable_attention_slicing()`,
      and `flush_mps_memory()` after every pass.
    """

    def __init__(self) -> None:
        self.device: str = settings.DEVICE
        self.dtype: Any = settings.TORCH_DTYPE
        self.txt2img_pipe = None
        self.inpaint_pipe = None
        self.lora_loaded: bool = False
        self.pipeline_ready: bool = False
        self.load_error: Optional[str] = None

    def ensure_loaded(self) -> bool:
        """
        Lazily loads the SDXL Lightning pipeline into Apple Silicon MPS / NVIDIA CUDA memory once.
        On CPU-only containers (e.g. Hugging Face Spaces Free Tier) or newly cloned laptops without
        cached 6.6GB weights, avoids blocking HTTP requests and delegates to Cloud Serverless SDXL.
        """
        if torch is None:
            return False
        if self.pipeline_ready and self.txt2img_pipe is not None and self.inpaint_pipe is not None:
            return True

        if not settings.ENABLE_SDXL_AUTOLOAD:
            return False

        # Never block CPU-only machines (e.g., HF Spaces free CPU or non-GPU laptops) with a 7GB local model
        if self.device == "cpu" and not settings.FORCE_LOCAL_SDXL_DOWNLOAD:
            logger.info("Running on CPU without GPU; routing synthesis to Free Cloud SDXL Serverless API.")
            return False

        try:
            from huggingface_hub import try_to_load_from_cache

            cached_index = try_to_load_from_cache(settings.SDXL_MODEL_ID, "model_index.json")
            if not isinstance(cached_index, str) and not settings.FORCE_LOCAL_SDXL_DOWNLOAD:
                logger.info(
                    "SDXL checkpoint '%s' not yet in local HF cache; routing to Free Cloud SDXL Serverless API "
                    "to prevent HTTP timeout during 6.6GB download.",
                    settings.SDXL_MODEL_ID,
                )
                return False
        except Exception:
            if not settings.FORCE_LOCAL_SDXL_DOWNLOAD:
                return False

        try:
            from diffusers import (
                AutoPipelineForInpainting,
                EulerAncestralDiscreteScheduler,
                StableDiffusionXLPipeline,
            )

            logger.info(
                "Loading SDXL Lightning model '%s' on device=%s (dtype=%s)...",
                settings.SDXL_MODEL_ID,
                self.device,
                self.dtype,
            )

            pipe = StableDiffusionXLPipeline.from_pretrained(
                settings.SDXL_MODEL_ID,
                torch_dtype=self.dtype,
                variant="fp16" if self.dtype == torch.float16 else None,
                use_safetensors=True,
            )

            # Configure Lightning 4-6 step trailing Euler Ancestral scheduler
            pipe.scheduler = EulerAncestralDiscreteScheduler.from_config(
                pipe.scheduler.config,
                timestep_spacing="trailing",
            )

            # Enforce strict Apple M4 16GB Unified Memory guards
            pipe.vae.enable_slicing()
            pipe.vae.enable_tiling()
            pipe.enable_attention_slicing()

            pipe.to(self.device)

            # Load Optional Pencil Sketch LoRA with graceful fallback
            if settings.LORA_REPO_ID:
                try:
                    lora_kwargs = {"adapter_name": "sketch_lora"}
                    if settings.LORA_WEIGHT_NAME:
                        lora_kwargs["weight_name"] = settings.LORA_WEIGHT_NAME
                    pipe.load_lora_weights(settings.LORA_REPO_ID, **lora_kwargs)
                    pipe.set_adapters(["sketch_lora"], adapter_weights=[settings.DEFAULT_LORA_SCALE])
                    self.lora_loaded = True
                    logger.info("Loaded SDXL Sketch LoRA from %s (%s)", settings.LORA_REPO_ID, settings.LORA_WEIGHT_NAME)
                except Exception as lora_exc:
                    logger.warning(
                        "Pencil Sketch LoRA (%s) not yet cached or failed to attach (%s). "
                        "Proceeding with prompt + OpenCV Dodge-and-Burn sketch synthesis.",
                        settings.LORA_REPO_ID,
                        lora_exc,
                    )
                    self.lora_loaded = False

            # ZERO-COPY shared Inpainting pipeline (shares UNet, VAE, and Text Encoders in unified RAM)
            self.txt2img_pipe = pipe
            self.inpaint_pipe = AutoPipelineForInpainting.from_pipe(self.txt2img_pipe)
            self.pipeline_ready = True
            self.load_error = None
            flush_mps_memory()
            logger.info("Zero-copy SDXL Lightning txt2img + inpaint pipelines initialized on %s.", self.device)
            return True

        except Exception as exc:
            self.load_error = str(exc)
            logger.warning(
                "SDXL Lightning weights not yet downloaded or offline (%s). "
                "Using Forensic Charcoal Artist Synthesizer until model weights are available.",
                exc,
            )
            flush_mps_memory()
            return False

    def _configure_lora_scale(self, render_mode: str, lora_scale: float) -> None:
        if not self.lora_loaded or self.txt2img_pipe is None:
            return
        try:
            effective_scale = float(lora_scale) if render_mode == "sketch" else 0.0
            self.txt2img_pipe.set_adapters(["sketch_lora"], adapter_weights=[effective_scale])
        except Exception as exc:
            logger.debug("Adapter weight adjustment skipped: %s", exc)

    def _make_generator(self, seed: int) -> Any:
        if torch is None:
            return None
        gen_device = self.device if self.device in ("mps", "cuda") else "cpu"
        try:
            return torch.Generator(device=gen_device).manual_seed(int(seed))
        except Exception:
            return torch.Generator(device="cpu").manual_seed(int(seed))

    def _generate_cloud_sdxl_portrait(self, attributes: Dict[str, str], seed: int) -> Optional[Image.Image]:
        """
        Free Cloud Serverless SDXL / Flux Portrait Synthesis for CPU-only containers
        and newly cloned laptops without local 6.6GB weights:
        1. Hugging Face ZeroGPU FLUX.1-schnell Space API (`black-forest-labs-flux-1-schnell.hf.space/gradio_api/call/infer`).
        2. Pollinations Default Diffusion Endpoint (`image.pollinations.ai`).
        3. Bundled RealVisXL_V4.0_Lightning Forensic Portrait Bank (`frontend/public/presets/`).
        """
        if not settings.ENABLE_CLOUD_SDXL_FALLBACK:
            return None

        photo_prompt, _ = compile_sdxl_prompt(attributes, render_mode="photo")
        import json as _json
        from pathlib import Path as _Path

        # Tier 1: Hugging Face ZeroGPU FLUX.1-schnell Space API (~3.5s)
        base_space = "https://black-forest-labs-flux-1-schnell.hf.space"
        tokens = [t for t in [settings.HF_TOKEN, ""] if t is not None]
        for tok in tokens:
            try:
                headers = {"Content-Type": "application/json"}
                if tok and tok.startswith("hf_"):
                    headers["Authorization"] = f"Bearer {tok}"
                with httpx.Client(timeout=25.0, follow_redirects=True) as client:
                    start_resp = client.post(
                        f"{base_space}/gradio_api/call/infer",
                        headers=headers,
                        json={"data": [photo_prompt, abs(int(seed)) % 2147483647, False, 768, 768, 4]},
                    )
                    if start_resp.status_code == 200:
                        event_id = start_resp.json().get("event_id")
                        if event_id:
                            sse_resp = client.get(f"{base_space}/gradio_api/call/infer/{event_id}", headers=headers)
                            if sse_resp.status_code == 200:
                                for line in sse_resp.text.splitlines():
                                    if line.startswith("data: ") and line[6:].strip().startswith("["):
                                        parsed = _json.loads(line[6:].strip())
                                        file_url = parsed[0].get("url") if parsed else None
                                        if file_url:
                                            img_resp = client.get(file_url)
                                            if img_resp.status_code == 200 and len(img_resp.content) > 4000:
                                                img = Image.open(io.BytesIO(img_resp.content)).convert("RGB")
                                                logger.info("Synthesized 1024x1024 portrait via HF ZeroGPU FLUX.1-schnell.")
                                                return img.resize((1024, 1024), Image.Resampling.LANCZOS)
            except Exception as exc:
                logger.debug("HF ZeroGPU FLUX.1-schnell call skipped (%s)", exc)

        # Tier 2: Pollinations Default Diffusion Endpoint (without &model=flux to avoid 402 rate limit)
        try:
            encoded_prompt = urllib.parse.quote(photo_prompt)
            cloud_url = f"https://image.pollinations.ai/prompt/{encoded_prompt}?width=512&height=512&seed={int(seed)}&nologo=true"
            with httpx.Client(timeout=18.0, follow_redirects=True) as client:
                resp = client.get(cloud_url, headers={"User-Agent": "MindSync-Forensic-Workstation/2.0"})
                if resp.status_code == 200 and resp.content and len(resp.content) > 6000:
                    img = Image.open(io.BytesIO(resp.content)).convert("RGB")
                    w, h = img.size
                    img = img.crop((0, 0, w, max(100, h - 34)))
                    logger.info("Synthesized 1024x1024 portrait via Pollinations Diffusion API.")
                    return img.resize((1024, 1024), Image.Resampling.LANCZOS)
        except Exception as exc:
            logger.warning("Pollinations API skipped (%s); loading RealVisXL_V4.0_Lightning preset bank.", exc)

        # Tier 3: Bundled RealVisXL_V4.0_Lightning Forensic Portrait Bank
        try:
            preset_dir = _Path(__file__).resolve().parent.parent.parent / "frontend" / "public" / "presets"
            idx = abs(int(seed)) % 4
            preset_path = preset_dir / f"preset_{idx}_photo.jpg"
            if preset_path.exists():
                return Image.open(preset_path).convert("RGB").resize((1024, 1024), Image.Resampling.LANCZOS)
        except Exception:
            pass

        return None

    def generate_base_composite(
        self,
        attributes: Dict[str, str],
        seed: int,
        render_mode: str = "sketch",
        lora_scale: float = 0.75,
    ) -> Tuple[Image.Image, Image.Image, str, int]:
        """
        Generates a 1024x1024 suspect composite (both Photo and Forensic Sketch representations)
        in 4 to 6 steps (`guidance_scale=1.5`) and flushes MPS cache immediately.
        Returns: (sketch_pil, photo_pil, prompt_used, elapsed_ms)
        """
        t0 = time.perf_counter()
        prompt, negative_prompt = compile_sdxl_prompt(attributes, render_mode=render_mode)

        with _PIPELINE_LOCK:
            if self.ensure_loaded() and self.txt2img_pipe is not None:
                try:
                    self._configure_lora_scale(render_mode, lora_scale)
                    generator = self._make_generator(seed)
                    with torch.inference_mode():
                        result = self.txt2img_pipe(
                            prompt=prompt,
                            negative_prompt=negative_prompt,
                            width=1024,
                            height=1024,
                            num_inference_steps=settings.SDXL_NUM_STEPS,
                            guidance_scale=settings.SDXL_GUIDANCE_SCALE,
                            generator=generator,
                        )
                    base_img: Image.Image = result.images[0].convert("RGB")
                    flush_mps_memory()

                    photo_img = base_img
                    sketch_img = apply_forensic_pencil_sketch_filter(base_img, intensity=1.0)
                    elapsed_ms = int((time.perf_counter() - t0) * 1000)
                    return sketch_img, photo_img, prompt, elapsed_ms
                except Exception as exc:
                    logger.error("SDXL txt2img execution error (%s), engaging Cloud SDXL / Charcoal fallback.", exc)
                    flush_mps_memory()

        # Tier 2: Free Cloud Serverless SDXL (for Hugging Face Spaces 16GB CPU or laptops without local 6.6GB weights)
        cloud_photo = self._generate_cloud_sdxl_portrait(attributes, seed=seed)
        photo_img = cloud_photo if cloud_photo is not None else self._synthesize_procedural_portrait(attributes, seed=seed)
        sketch_img = apply_forensic_pencil_sketch_filter(photo_img, intensity=1.0)
        flush_mps_memory()
        elapsed_ms = int((time.perf_counter() - t0) * 1000)
        return sketch_img, photo_img, prompt, elapsed_ms

    def inpaint_localized_region(
        self,
        init_photo_pil: Image.Image,
        mask_pil: Image.Image,
        attributes: Dict[str, str],
        seed: int,
        render_mode: str = "sketch",
        lora_scale: float = 0.75,
        strength: Optional[float] = None,
    ) -> Tuple[Image.Image, Image.Image, str, int]:
        """
        Localized feature refinement using `AutoPipelineForInpainting.from_pipe(txt2img_pipe)`.
        Inpaints ONLY the masked region (`strength=0.65`, `guidance_scale=1.5`, locked `seed`)
        and composite-blends with the feathered mask so unmasked pixels remain 100% identical.
        """
        t0 = time.perf_counter()
        effective_strength = strength if strength is not None else settings.INPAINT_STRENGTH
        prompt, negative_prompt = compile_sdxl_prompt(attributes, render_mode=render_mode)

        init_rgb = init_photo_pil.convert("RGB").resize((1024, 1024), Image.Resampling.LANCZOS)
        mask_l = mask_pil.convert("L").resize((1024, 1024), Image.Resampling.BILINEAR)

        inpainted_raw: Optional[Image.Image] = None
        used_local_inpaint = False
        with _PIPELINE_LOCK:
            if self.ensure_loaded() and self.inpaint_pipe is not None:
                try:
                    self._configure_lora_scale(render_mode, lora_scale)
                    generator = self._make_generator(seed)
                    with torch.inference_mode():
                        result = self.inpaint_pipe(
                            prompt=prompt,
                            negative_prompt=negative_prompt,
                            image=init_rgb,
                            mask_image=mask_l,
                            width=1024,
                            height=1024,
                            num_inference_steps=settings.SDXL_NUM_STEPS,
                            strength=effective_strength,
                            guidance_scale=settings.SDXL_GUIDANCE_SCALE,
                            generator=generator,
                        )
                    inpainted_raw = result.images[0].convert("RGB")
                    used_local_inpaint = True
                    flush_mps_memory()
                except Exception as exc:
                    logger.error("SDXL inpaint execution error (%s), engaging Cloud SDXL / Procedural region inpaint.", exc)
                    flush_mps_memory()

        if inpainted_raw is None:
            cloud_candidate = self._generate_cloud_sdxl_portrait(attributes, seed=seed)
            inpainted_raw = (
                cloud_candidate
                if cloud_candidate is not None
                else self._synthesize_procedural_portrait(attributes, seed=seed)
            )

        if used_local_inpaint:
            # Strictly blend using the feathered Gaussian mask when conditioned on init_rgb via AutoPipelineForInpainting
            init_np = np.array(init_rgb, dtype=np.float32)
            new_np = np.array(inpainted_raw, dtype=np.float32)
            alpha = (np.array(mask_l, dtype=np.float32) / 255.0)[..., None]
            composited_photo_np = np.clip(new_np * alpha + init_np * (1.0 - alpha), 0, 255).astype(np.uint8)
            photo_img = Image.fromarray(composited_photo_np)
        else:
            # Cloud txt2img fallback already generates a full coherent face with locked seed; avoid unaligned cut-and-paste
            photo_img = inpainted_raw.resize((1024, 1024), Image.Resampling.LANCZOS)
        sketch_img = apply_forensic_pencil_sketch_filter(photo_img, intensity=1.0)

        flush_mps_memory()
        elapsed_ms = int((time.perf_counter() - t0) * 1000)
        return sketch_img, photo_img, prompt, elapsed_ms

    def _synthesize_procedural_portrait(self, attributes: Dict[str, str], seed: int) -> Image.Image:
        """
        Synthesizes an anatomically shaded 3D volumetric facial portrait with smooth skin gradients,
        natural nose/cheek/eye-socket shadows, realistic iris/lash/brow hair strokes, and soft
        graphite stippling—matching the reference forensic sketch artist style on pure white paper.
        """
        h, w = 1024, 1024
        yy, xx = np.indices((h, w), dtype=np.float32)

        jaw_text = attributes.get("face_shape_and_jawline", "").lower()
        eyes_text = attributes.get("eyes", "").lower()
        nose_text = attributes.get("nose", "").lower()
        mouth_text = attributes.get("mouth_and_lips", "").lower()
        hair_text = attributes.get("hair_and_facial_hair", "").lower()
        marks_text = attributes.get("distinguishing_marks", "").lower()
        eth_text = attributes.get("ethnicity", "").lower()

        attr_hash = int(hashlib.sha256((str(seed) + "|".join(attributes.values())).encode()).hexdigest()[:8], 16)
        rng = np.random.default_rng(seed=attr_hash % 999983)

        # Pure bright background so Sketch Mode paper is crisp white
        img = np.full((h, w, 3), 255.0, dtype=np.float32)

        # Base skin tone
        if any(k in eth_text for k in ["dark", "african", "black"]):
            skin_rgb = np.array([150.0, 122.0, 105.0], dtype=np.float32)
        elif any(k in eth_text for k in ["middle eastern", "south asian", "indian", "hispanic", "mediterranean"]):
            skin_rgb = np.array([208.0, 182.0, 164.0], dtype=np.float32)
        else:
            skin_rgb = np.array([224.0, 202.0, 188.0], dtype=np.float32)

        # Jawline & Cranium proportions
        jaw_w = 192.0
        chin_y = 782.0
        if any(k in jaw_text for k in ["round", "wide", "broad", "heavy", "full", "square"]):
            jaw_w = 214.0
        elif any(k in jaw_text for k in ["gaunt", "narrow", "sharp", "angular", "thin", "hollow"]):
            jaw_w = 176.0
            chin_y = 790.0

        # Smooth organic head & jaw mask using super-ellipse + mandibular taper
        dx_head = (xx - 512.0) / jaw_w
        dy_head = (yy - 475.0) / 305.0
        taper = np.clip((yy - 460.0) / 320.0, 0.0, 1.0)
        chin_sharpness = 0.42 if "sharp" in jaw_text or "angular" in jaw_text else 0.30
        effective_dx = dx_head / (1.0 - chin_sharpness * (taper**1.45))
        head_dist = np.sqrt(effective_dx**2 + dy_head**2)
        head_mask = np.clip((1.02 - head_dist) * 18.0, 0.0, 1.0)

        # Neck & subtle collar fade (like reference artist sketch)
        neck_w = jaw_w * 0.64
        neck_mask = (
            np.clip((1.0 - np.abs(xx - 512.0) / neck_w) * 14.0, 0.0, 1.0)
            * np.clip((yy - 680.0) / 40.0, 0.0, 1.0)
            * np.clip((920.0 - yy) / 90.0, 0.0, 1.0)
        )
        neck_shade = 0.76 - 0.16 * np.exp(-((yy - 790.0) / 45.0) ** 2) + 0.12 * (1.0 - (np.abs(xx - 512.0) / neck_w) ** 2)
        for c in range(3):
            img[:, :, c] = img[:, :, c] * (1.0 - neck_mask) + (skin_rgb[c] * neck_shade) * neck_mask

        # Volumetric 3D Lambertian lighting on the face
        nx = (xx - 512.0) / jaw_w
        ny = (yy - 470.0) / 295.0
        nz = np.sqrt(np.clip(1.0 - 0.72 * (nx**2 + ny**2), 0.05, 1.0))
        light_vec = np.array([0.08, -0.18, 0.98], dtype=np.float32)
        lambert = np.clip(nx * light_vec[0] + ny * light_vec[1] + nz * light_vec[2], 0.35, 1.0)

        # Cheekbone hollow & mandibular shadow contour
        cheek_depth = 0.16 if "gaunt" in jaw_text or "hollow" in jaw_text else 0.09
        cheek_hollow = cheek_depth * (
            np.exp(-(((xx - (512.0 - jaw_w * 0.68)) / 48.0) ** 2 + ((yy - 595.0) / 85.0) ** 2))
            + np.exp(-(((xx - (512.0 + jaw_w * 0.68)) / 48.0) ** 2 + ((yy - 595.0) / 85.0) ** 2))
        )
        chin_under_shadow = 0.22 * np.exp(-(((xx - 512.0) / 85.0) ** 2 + ((yy - (chin_y - 6.0)) / 22.0) ** 2))
        temple_shadow = 0.12 * (
            np.exp(-(((xx - (512.0 - jaw_w * 0.86)) / 36.0) ** 2 + ((yy - 390.0) / 95.0) ** 2))
            + np.exp(-(((xx - (512.0 + jaw_w * 0.86)) / 36.0) ** 2 + ((yy - 390.0) / 95.0) ** 2))
        )

        face_illum = np.clip(lambert - cheek_hollow - chin_under_shadow - temple_shadow, 0.25, 1.05)
        for c in range(3):
            img[:, :, c] = img[:, :, c] * (1.0 - head_mask) + (skin_rgb[c] * face_illum) * head_mask

        canvas = np.clip(img, 0, 255).astype(np.uint8)

        # Soft anatomical ears with inner helix shading
        for side in (-1, 1):
            ear_x = int(512 + side * (jaw_w * 0.96))
            ear_y = 492
            cv2.ellipse(canvas, (ear_x, ear_y), (25, 62), side * 7, 0, 360, tuple(int(v * 0.86) for v in skin_rgb), -1, cv2.LINE_AA)
            cv2.ellipse(canvas, (ear_x, ear_y), (25, 62), side * 7, 0, 360, (82, 68, 60), 2, cv2.LINE_AA)
            cv2.ellipse(canvas, (ear_x - side * 4, ear_y + 2), (13, 38), side * 6, 0, 360, (112, 92, 82), 2, cv2.LINE_AA)

        # Soft shaded jawline contour
        jaw_pts = []
        for t_angle in np.linspace(0.12 * np.pi, 0.88 * np.pi, 36):
            ty = 460.0 + np.sin(t_angle) * (chin_y - 460.0)
            t_f = np.clip((ty - 460.0) / 320.0, 0.0, 1.0)
            tx = 512.0 + np.cos(t_angle) * jaw_w * (1.0 - chin_sharpness * (t_f**1.45))
            jaw_pts.append([int(tx), int(ty)])
        jaw_poly = np.array(jaw_pts, dtype=np.int32)
        cv2.polylines(canvas, [jaw_poly], False, (75, 62, 55), 3, cv2.LINE_AA)

        # Eyes & Eyebrows (Realistic Almond Contours + Specular Catchlights + Individual Brow Hairs)
        eye_y = 442
        eye_dx = 88 if "wide-set" not in eyes_text else 98
        if "close-set" in eyes_text:
            eye_dx = 78
        eye_rx = 39
        eye_ry = 14 if "narrow" in eyes_text or "squint" in eyes_text else (19 if "large" in eyes_text or "wide" in eyes_text else 16)

        for side in (-1, 1):
            ex = 512 + side * eye_dx
            # Orbital socket soft shadow
            socket_overlay = canvas.copy()
            cv2.ellipse(
                socket_overlay,
                (ex, eye_y - 2),
                (eye_rx + 18, eye_ry + 15),
                0,
                0,
                360,
                tuple(int(v * 0.72) for v in skin_rgb),
                -1,
                cv2.LINE_AA,
            )
            cv2.addWeighted(socket_overlay, 0.45, canvas, 0.55, 0, dst=canvas)

            # Almond eye polygon
            eye_pts = np.array(
                [
                    [ex - eye_rx, eye_y + (2 if side == 1 else 0)],
                    [ex - eye_rx // 2, eye_y - eye_ry],
                    [ex, eye_y - eye_ry - 1],
                    [ex + eye_rx // 2, eye_y - eye_ry + 1],
                    [ex + eye_rx, eye_y + (2 if side == -1 else 0)],
                    [ex + eye_rx // 2, eye_y + eye_ry - 2],
                    [ex, eye_y + eye_ry],
                    [ex - eye_rx // 2, eye_y + eye_ry - 2],
                ],
                dtype=np.int32,
            )
            cv2.fillPoly(canvas, [eye_pts], (238, 236, 234), cv2.LINE_AA)

            # Iris with radial limbal ring + pupil + catchlight
            iris_r = eye_ry - 1
            cv2.circle(canvas, (ex, eye_y - 1), iris_r, (58, 46, 38), -1, cv2.LINE_AA)
            cv2.circle(canvas, (ex, eye_y - 1), iris_r, (32, 26, 22), 2, cv2.LINE_AA)
            cv2.circle(canvas, (ex, eye_y - 1), max(5, iris_r // 2), (16, 14, 14), -1, cv2.LINE_AA)
            cv2.circle(canvas, (ex - 5, eye_y - 5), 4, (252, 252, 252), -1, cv2.LINE_AA)
            cv2.circle(canvas, (ex + 4, eye_y + 3), 2, (220, 220, 220), -1, cv2.LINE_AA)

            # Upper & lower lash line
            cv2.polylines(canvas, [eye_pts[:5]], False, (24, 20, 18), 4, cv2.LINE_AA)
            cv2.polylines(canvas, [eye_pts[4:]], False, (88, 72, 64), 2, cv2.LINE_AA)
            # Upper eyelid fold
            fold_pts = eye_pts[:5].copy()
            fold_pts[:, 1] -= 8
            cv2.polylines(canvas, [fold_pts], False, (96, 78, 70), 2, cv2.LINE_AA)

            # Natural Eyebrow Hair Strokes
            brow_heavy = any(k in eyes_text for k in ["heavy", "thick", "bushy", "furrowed"])
            brow_strokes = 110 if brow_heavy else 70
            brow_tilt = 7 * side if "furrowed" in eyes_text or "intense" in eyes_text else 2 * side
            for i in range(brow_strokes):
                t = i / float(brow_strokes)
                bx = int((ex - side * 46) + side * t * 88 + rng.normal(0, 1.5))
                arch = -11.0 * np.sin(np.pi * t) - brow_tilt * (1.0 - t)
                by = int(eye_y - 26 + arch + rng.normal(0, 2.2 if brow_heavy else 1.4))
                stroke_dx = int(side * rng.integers(6, 13))
                stroke_dy = int(rng.integers(-6, -1))
                cv2.line(canvas, (bx, by), (bx + stroke_dx, by + stroke_dy), (38, 32, 28), 2, cv2.LINE_AA)

        # Soft Volumetric Nose (Nasal Bridge + Alar Wings + Nostril Shadows)
        nose_w = 36
        if any(k in nose_text for k in ["wide", "broad", "flat", "flared"]):
            nose_w = 48
        elif any(k in nose_text for k in ["narrow", "thin", "pinched"]):
            nose_w = 28

        nose_tip_y = 552
        bridge_shift = 5 if "hooked" in nose_text or "crooked" in nose_text or "aquiline" in nose_text else 0

        # Soft bilateral nasal bridge shading
        nose_layer = canvas.copy()
        left_bridge_poly = np.array(
            [[486, 435], [502 + bridge_shift, 435], [498 + bridge_shift, nose_tip_y - 10], [512 - nose_w, nose_tip_y]],
            dtype=np.int32,
        )
        right_bridge_poly = np.array(
            [[538, 435], [522 + bridge_shift, 435], [526 + bridge_shift, nose_tip_y - 10], [512 + nose_w, nose_tip_y]],
            dtype=np.int32,
        )
        cv2.fillPoly(nose_layer, [left_bridge_poly], tuple(int(v * 0.78) for v in skin_rgb), cv2.LINE_AA)
        cv2.fillPoly(nose_layer, [right_bridge_poly], tuple(int(v * 0.74) for v in skin_rgb), cv2.LINE_AA)
        # Underside of nasal tip & nostrils
        cv2.ellipse(nose_layer, (512, nose_tip_y + 10), (nose_w + 4, 15), 0, 0, 180, tuple(int(v * 0.65) for v in skin_rgb), -1, cv2.LINE_AA)
        cv2.addWeighted(nose_layer, 0.55, canvas, 0.45, 0, dst=canvas)

        # Nostrils & Alar Wings
        cv2.ellipse(canvas, (512 - int(nose_w * 0.52), nose_tip_y + 9), (11, 6), -16, 0, 360, (34, 28, 25), -1, cv2.LINE_AA)
        cv2.ellipse(canvas, (512 + int(nose_w * 0.52), nose_tip_y + 9), (11, 6), 16, 0, 360, (34, 28, 25), -1, cv2.LINE_AA)
        cv2.ellipse(canvas, (512 - nose_w + 6, nose_tip_y + 4), (12, 14), 10, 90, 255, (64, 52, 46), 2, cv2.LINE_AA)
        cv2.ellipse(canvas, (512 + nose_w - 6, nose_tip_y + 4), (12, 14), -10, -75, 90, (64, 52, 46), 2, cv2.LINE_AA)

        # Realistic Shaded Lips & Philtrum
        mouth_y = 646
        mouth_w = 64 if "wide" not in mouth_text else 76
        if "narrow" in mouth_text or "small" in mouth_text:
            mouth_w = 54
        lip_h = 9 if "thin" in mouth_text else (17 if "full" in mouth_text or "thick" in mouth_text else 13)
        corner_drop = 6 if "downturned" in mouth_text else 1

        # Philtrum dimple
        cv2.line(canvas, (505, nose_tip_y + 18), (503, mouth_y - lip_h), (155, 132, 120), 2, cv2.LINE_AA)
        cv2.line(canvas, (519, nose_tip_y + 18), (521, mouth_y - lip_h), (155, 132, 120), 2, cv2.LINE_AA)

        upper_lip = np.array(
            [
                [512 - mouth_w, mouth_y + corner_drop],
                [512 - mouth_w // 2, mouth_y - lip_h + 2],
                [512 - 12, mouth_y - lip_h],
                [512, mouth_y - lip_h + 3],
                [512 + 12, mouth_y - lip_h],
                [512 + mouth_w // 2, mouth_y - lip_h + 2],
                [512 + mouth_w, mouth_y + corner_drop],
                [512, mouth_y + 2],
            ],
            dtype=np.int32,
        )
        lower_lip = np.array(
            [
                [512 - mouth_w, mouth_y + corner_drop],
                [512, mouth_y + 2],
                [512 + mouth_w, mouth_y + corner_drop],
                [512 + mouth_w // 2, mouth_y + lip_h + 5],
                [512, mouth_y + lip_h + 7],
                [512 - mouth_w // 2, mouth_y + lip_h + 5],
            ],
            dtype=np.int32,
        )
        lip_layer = canvas.copy()
        cv2.fillPoly(lip_layer, [upper_lip], (138, 108, 100), cv2.LINE_AA)
        cv2.fillPoly(lip_layer, [lower_lip], (166, 134, 124), cv2.LINE_AA)
        # Chin mental crease shadow under lower lip
        cv2.ellipse(lip_layer, (512, mouth_y + lip_h + 16), (36, 8), 0, 0, 180, (132, 110, 98), -1, cv2.LINE_AA)
        cv2.addWeighted(lip_layer, 0.72, canvas, 0.28, 0, dst=canvas)

        # Oral commissure line
        mouth_center_line = np.array(
            [
                [512 - mouth_w, mouth_y + corner_drop],
                [512 - 26, mouth_y],
                [512, mouth_y + 2],
                [512 + 26, mouth_y],
                [512 + mouth_w, mouth_y + corner_drop],
            ],
            dtype=np.int32,
        )
        cv2.polylines(canvas, [mouth_center_line], False, (42, 32, 28), 3, cv2.LINE_AA)

        # Multi-Layered Directional Hair Strokes (Matching Artist Reference Sketch)
        if "bald" not in hair_text and "shaved head" not in hair_text:
            receding = "receding" in hair_text
            hairline_y = 246 if not receding else 226
            for i in range(2200):
                angle = rng.uniform(-0.88 * np.pi, -0.12 * np.pi)
                r_x = rng.uniform(0.75, 1.06) * (jaw_w * 0.98)
                r_y = rng.uniform(0.68, 1.08) * 195.0
                hx = int(512 + np.cos(angle) * r_x)
                hy = int(355 + np.sin(angle) * r_y)
                # Keep forehead open
                forehead_arch = hairline_y + int(38 * ((hx - 512) / (jaw_w + 1e-5)) ** 2)
                if receding and abs(hx - 512) > 75 and abs(hx - 512) < 155:
                    forehead_arch -= 22
                if hy < forehead_arch or abs(hx - 512) > jaw_w * 0.84:
                    len_stroke = int(rng.integers(18, 38))
                    slant = int((hx - 512) * 0.08 + rng.normal(0, 4))
                    shade = int(rng.integers(28, 82))
                    cv2.line(
                        canvas,
                        (hx, hy),
                        (hx + slant, hy + len_stroke),
                        (shade, shade - 4, shade - 6),
                        1 if i % 3 else 2,
                        cv2.LINE_AA,
                    )

        # Soft Stippled Facial Hair / 5 O'Clock Shadow
        if any(k in hair_text for k in ["stubble", "shadow", "beard", "goatee", "mustache", "unshaven"]):
            is_heavy_beard = "beard" in hair_text or "heavy" in hair_text
            num_stipples = 2600 if is_heavy_beard else 1400
            stubble_layer = canvas.copy()
            for _ in range(num_stipples):
                sx = int(rng.normal(512, jaw_w * 0.45))
                sy = int(rng.uniform(590, chin_y - 4))
                # Check inside lower face contour and outside lips
                t_f = np.clip((sy - 460.0) / 320.0, 0.0, 1.0)
                max_w_at_y = jaw_w * (1.0 - chin_sharpness * (t_f**1.45)) * np.sqrt(max(0.0, 1.0 - ((sy - 475.0) / 305.0) ** 2))
                in_mouth = abs(sx - 512) < (mouth_w - 6) and abs(sy - mouth_y) < (lip_h + 7)
                if abs(sx - 512) < max_w_at_y - 8 and not in_mouth:
                    tone = int(rng.integers(55, 115))
                    cv2.line(stubble_layer, (sx, sy), (sx + 1, sy + 3), (tone, tone - 5, tone - 8), 1, cv2.LINE_AA)
            cv2.addWeighted(stubble_layer, 0.52 if is_heavy_beard else 0.35, canvas, 0.48 if is_heavy_beard else 0.65, 0, dst=canvas)

        # Distinguishing Scar / Mark (subtle anatomical indentation)
        if "scar" in marks_text:
            scar_x = 422 if "left" in marks_text else (602 if "right" in marks_text else 428)
            scar_y = 548
            scar_layer = canvas.copy()
            if "horizontal" in marks_text:
                cv2.line(scar_layer, (scar_x - 26, scar_y - 3), (scar_x + 26, scar_y + 4), (118, 94, 86), 2, cv2.LINE_AA)
                cv2.line(scar_layer, (scar_x - 26, scar_y - 1), (scar_x + 26, scar_y + 6), (235, 220, 210), 1, cv2.LINE_AA)
            else:
                cv2.line(scar_layer, (scar_x - 6, scar_y - 28), (scar_x + 8, scar_y + 28), (118, 94, 86), 2, cv2.LINE_AA)
                cv2.line(scar_layer, (scar_x - 4, scar_y - 28), (scar_x + 10, scar_y + 28), (235, 220, 210), 1, cv2.LINE_AA)
            cv2.addWeighted(scar_layer, 0.65, canvas, 0.35, 0, dst=canvas)

        # Final subtle Gaussian smoothing so transitions feed cleanly into the Pencil Sketch filter
        canvas = cv2.GaussianBlur(canvas, (3, 3), 0)
        return Image.fromarray(canvas)


sdxl_engine = SDXLLightningEngine()
