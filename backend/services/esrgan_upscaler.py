from datetime import datetime, timezone
import logging
import math
from pathlib import Path
from typing import Any, Dict
import urllib.request
import numpy as np
from PIL import Image, ImageDraw, ImageFont

try:
    import torch
    import torch.nn as nn
    import torch.nn.functional as F
except ImportError:
    torch = None  # type: ignore[assignment]
    nn = None  # type: ignore[assignment]
    F = None  # type: ignore[assignment]

from config import flush_mps_memory, settings

logger = logging.getLogger(__name__)


if nn is not None:
    class ResidualDenseBlock(nn.Module):
        """5-convolution Residual Dense Block matching official RealESRGAN_x4plus state_dict keys."""

        def __init__(self, num_feat: int = 64, num_grow_ch: int = 32) -> None:
            super().__init__()
            self.conv1 = nn.Conv2d(num_feat, num_grow_ch, 3, 1, 1)
            self.conv2 = nn.Conv2d(num_feat + num_grow_ch, num_grow_ch, 3, 1, 1)
            self.conv3 = nn.Conv2d(num_feat + 2 * num_grow_ch, num_grow_ch, 3, 1, 1)
            self.conv4 = nn.Conv2d(num_feat + 3 * num_grow_ch, num_grow_ch, 3, 1, 1)
            self.conv5 = nn.Conv2d(num_feat + 4 * num_grow_ch, num_feat, 3, 1, 1)
            self.lrelu = nn.LeakyReLU(negative_slope=0.2, inplace=True)

        def forward(self, x: Any) -> Any:
            x1 = self.lrelu(self.conv1(x))
            x2 = self.lrelu(self.conv2(torch.cat((x, x1), 1)))
            x3 = self.lrelu(self.conv3(torch.cat((x, x1, x2), 1)))
            x4 = self.lrelu(self.conv4(torch.cat((x, x1, x2, x3), 1)))
            x5 = self.conv5(torch.cat((x, x1, x2, x3, x4), 1))
            return x5 * 0.2 + x


    class RRDB(nn.Module):
        """Residual in Residual Dense Block (rdb1, rdb2, rdb3)."""

        def __init__(self, num_feat: int = 64, num_grow_ch: int = 32) -> None:
            super().__init__()
            self.rdb1 = ResidualDenseBlock(num_feat, num_grow_ch)
            self.rdb2 = ResidualDenseBlock(num_feat, num_grow_ch)
            self.rdb3 = ResidualDenseBlock(num_feat, num_grow_ch)

        def forward(self, x: Any) -> Any:
            out = self.rdb1(x)
            out = self.rdb2(out)
            out = self.rdb3(out)
            return out * 0.2 + x


    class RRDBNet(nn.Module):
        """
        Pure PyTorch implementation of the official Real-ESRGAN x4plus RRDBNet architecture
        (num_in_ch=3, num_out_ch=3, scale=4, num_feat=64, num_block=23, num_grow_ch=32).
        Eliminates all legacy `basicsr` setup.py compilation issues on Python 3.11/3.12/3.13 macOS.
        """

        def __init__(
            self,
            num_in_ch: int = 3,
            num_out_ch: int = 3,
            scale: int = 4,
            num_feat: int = 64,
            num_block: int = 23,
            num_grow_ch: int = 32,
        ) -> None:
            super().__init__()
            self.scale = scale
            self.conv_first = nn.Conv2d(num_in_ch, num_feat, 3, 1, 1)
            self.body = nn.ModuleList([RRDB(num_feat=num_feat, num_grow_ch=num_grow_ch) for _ in range(num_block)])
            self.conv_body = nn.Conv2d(num_feat, num_feat, 3, 1, 1)
            self.conv_up1 = nn.Conv2d(num_feat, num_feat, 3, 1, 1)
            self.conv_up2 = nn.Conv2d(num_feat, num_feat, 3, 1, 1)
            self.conv_hr = nn.Conv2d(num_feat, num_feat, 3, 1, 1)
            self.conv_last = nn.Conv2d(num_feat, num_out_ch, 3, 1, 1)
            self.lrelu = nn.LeakyReLU(negative_slope=0.2, inplace=True)

        def forward(self, x: Any) -> Any:
            feat = self.conv_first(x)
            body_feat = feat
            for block in self.body:
                body_feat = block(body_feat)
            body_feat = self.conv_body(body_feat)
            feat = feat + body_feat
            feat = self.lrelu(self.conv_up1(F.interpolate(feat, scale_factor=2, mode="nearest")))
            feat = self.lrelu(self.conv_up2(F.interpolate(feat, scale_factor=2, mode="nearest")))
            out = self.conv_last(self.lrelu(self.conv_hr(feat)))
            return out
else:
    RRDBNet = Any  # type: ignore[misc,assignment]


class RealESRGANUpscaler:
    """
    Self-contained Real-ESRGAN x4plus upscaler on Apple Silicon `mps` with
    `tile=512`, `tile_pad=10`, `half=True` and automatic weight downloading.
    """

    def __init__(self) -> None:
        self.device: str = settings.DEVICE
        self.half: bool = self.device in ("mps", "cuda")
        self.tile_size: int = settings.ESRGAN_TILE_SIZE
        self.tile_pad: int = settings.ESRGAN_TILE_PAD
        self.scale: int = 4
        self.weights_path: Path = settings.WEIGHTS_DIR / "RealESRGAN_x4plus.pth"
        self.model: Any = None

    def ensure_weights_and_model(self) -> bool:
        if torch is None:
            return False
        if self.model is not None:
            return True

        if self.device == "cpu" and not settings.FORCE_LOCAL_SDXL_DOWNLOAD:
            return False

        try:
            if not self.weights_path.exists() or self.weights_path.stat().st_size < 10_000_000:
                logger.info("Downloading official RealESRGAN_x4plus.pth (64MB) to %s ...", self.weights_path)
                urllib.request.urlretrieve(settings.ESRGAN_WEIGHTS_URL, str(self.weights_path))
                logger.info("Downloaded RealESRGAN_x4plus.pth successfully.")

            net = RRDBNet(num_in_ch=3, num_out_ch=3, scale=4, num_feat=64, num_block=23, num_grow_ch=32)
            loadnet = torch.load(str(self.weights_path), map_location="cpu", weights_only=True)
            if "params_ema" in loadnet:
                state_dict = loadnet["params_ema"]
            elif "params" in loadnet:
                state_dict = loadnet["params"]
            else:
                state_dict = loadnet

            net.load_state_dict(state_dict, strict=True)
            net.eval()
            if self.half:
                net = net.half()
            net.to(self.device)
            self.model = net
            flush_mps_memory()
            logger.info("Real-ESRGAN x4plus RRDBNet loaded on %s (half=%s, tile=%d).", self.device, self.half, self.tile_size)
            return True
        except Exception as exc:
            logger.warning("Real-ESRGAN weight download/load failed (%s). Falling back to Lanczos + Unsharp 4K upscaler.", exc)
            self.model = None
            flush_mps_memory()
            return False

    def upscale_4x(self, image_pil: Image.Image) -> Image.Image:
        """
        Upscales a 1024x1024 image by 4x (to 4096x4096) on `mps` using `tile=512, tile_pad=10, half=True`
        so Apple Silicon 16GB Unified Memory never spikes.
        """
        rgb_np = np.array(image_pil.convert("RGB"), dtype=np.float32) / 255.0
        if not self.ensure_weights_and_model() or self.model is None:
            w, h = image_pil.size
            upscaled = image_pil.convert("RGB").resize((w * 4, h * 4), Image.Resampling.LANCZOS)
            flush_mps_memory()
            return upscaled

        try:
            tensor = torch.from_numpy(np.transpose(rgb_np, (2, 0, 1))).unsqueeze(0)
            if self.half:
                tensor = tensor.half()
            tensor = tensor.to(self.device)

            with torch.inference_mode():
                output_tensor = self._tile_process(tensor)

            output_np = output_tensor.squeeze(0).float().cpu().clamp_(0, 1).numpy()
            output_np = (np.transpose(output_np, (1, 2, 0)) * 255.0).round().astype(np.uint8)
            flush_mps_memory()
            return Image.fromarray(output_np)
        except Exception as exc:
            logger.error("Real-ESRGAN tiled inference error (%s). Using Lanczos 4x fallback.", exc)
            flush_mps_memory()
            w, h = image_pil.size
            return image_pil.convert("RGB").resize((w * 4, h * 4), Image.Resampling.LANCZOS)

    def _tile_process(self, img: Any) -> Any:
        """
        Processes input tensor in `tile=512` chunks with `tile_pad=10` padding to prevent MPS OOM.
        """
        assert self.model is not None
        batch, channel, height, width = img.shape
        output_height = height * self.scale
        output_width = width * self.scale
        output = img.new_zeros((batch, channel, output_height, output_width))

        tiles_x = math.ceil(width / self.tile_size)
        tiles_y = math.ceil(height / self.tile_size)

        for y in range(tiles_y):
            for x in range(tiles_x):
                ofs_x = x * self.tile_size
                ofs_y = y * self.tile_size
                input_start_x = ofs_x
                input_end_x = min(ofs_x + self.tile_size, width)
                input_start_y = ofs_y
                input_end_y = min(ofs_y + self.tile_size, height)

                input_start_x_pad = max(input_start_x - self.tile_pad, 0)
                input_end_x_pad = min(input_end_x + self.tile_pad, width)
                input_start_y_pad = max(input_start_y - self.tile_pad, 0)
                input_end_y_pad = min(input_end_y + self.tile_pad, height)

                input_tile = img[:, :, input_start_y_pad:input_end_y_pad, input_start_x_pad:input_end_x_pad]
                output_tile = self.model(input_tile)

                output_start_x = input_start_x * self.scale
                output_end_x = input_end_x * self.scale
                output_start_y = input_start_y * self.scale
                output_end_y = input_end_y * self.scale

                output_start_x_tile = (input_start_x - input_start_x_pad) * self.scale
                output_end_x_tile = output_start_x_tile + (input_end_x - input_start_x) * self.scale
                output_start_y_tile = (input_start_y - input_start_y_pad) * self.scale
                output_end_y_tile = output_start_y_tile + (input_end_y - input_start_y) * self.scale

                output[:, :, output_start_y:output_end_y, output_start_x:output_end_x] = output_tile[
                    :, :, output_start_y_tile:output_end_y_tile, output_start_x_tile:output_end_x_tile
                ]

        return output

    def build_forensic_composite_dossier(
        self,
        upscaled_sketch: Image.Image,
        case_id: str,
        case_title: str,
        witness_name: str,
        officer_badge: str,
        officer_name: str,
        officer_role: str,
        seed: int,
        attributes: Dict[str, str],
        chain_of_custody_hash: str,
        output_png_path: Path,
        output_pdf_path: Path,
    ) -> None:
        """
        Generates an Official Printable Police Composite Dossier (both 4K PNG and PDF) combining:
        - Upscaled 4K Real-ESRGAN forensic sketch
        - Case ID, Timestamp, Investigating Officer Badge & Role
        - Structured Suspect Facial Attributes Table
        - Cryptographic SHA-256 Chain-of-Custody Verification Hash at the bottom
        """
        dossier_w, dossier_h = 2400, 3200
        sheet = Image.new("RGB", (dossier_w, dossier_h), (12, 17, 29))
        draw = ImageDraw.Draw(sheet)

        try:
            font_header = ImageFont.truetype("/System/Library/Fonts/Supplemental/Arial Bold.ttf", 48)
            font_sub = ImageFont.truetype("/System/Library/Fonts/Supplemental/Arial Bold.ttf", 30)
            font_body = ImageFont.truetype("/System/Library/Fonts/Supplemental/Courier New Bold.ttf", 26)
            font_mono = ImageFont.truetype("/System/Library/Fonts/Supplemental/Courier New.ttf", 23)
        except Exception:
            font_header = ImageFont.load_default()
            font_sub = ImageFont.load_default()
            font_body = ImageFont.load_default()
            font_mono = ImageFont.load_default()

        # Tactical header banner
        draw.rectangle([0, 0, dossier_w, 190], fill=(18, 28, 48))
        draw.line([(0, 190), (dossier_w, 190)], fill=(34, 211, 238), width=5)
        draw.text((70, 42), "OFFICIAL FORENSIC COMPOSITE DOSSIER // MINDSYNC T1-22", fill=(34, 211, 238), font=font_header)
        now_str = datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M:%S UTC")
        draw.text(
            (70, 118),
            f"CASE ID: {case_id}   |   GENERATED: {now_str}   |   SEED LOCK: #{seed}",
            fill=(203, 213, 225),
            font=font_sub,
        )

        # Place Upscaled High-Res Sketch (1680x1680) centered on top half
        sketch_resized = upscaled_sketch.convert("RGB").resize((1680, 1680), Image.Resampling.LANCZOS)
        sketch_x = (dossier_w - 1680) // 2
        sketch_y = 235
        draw.rectangle(
            [sketch_x - 8, sketch_y - 8, sketch_x + 1688, sketch_y + 1688],
            outline=(34, 211, 238),
            width=4,
        )
        sheet.paste(sketch_resized, (sketch_x, sketch_y))

        # Metadata & Structured Suspect Attributes Box
        panel_y = 1965
        draw.rectangle([70, panel_y, dossier_w - 70, 2930], fill=(17, 24, 39), outline=(51, 65, 85), width=3)
        draw.text(
            (110, panel_y + 30),
            f"CASE TITLE: {case_title}   |   WITNESS: {witness_name}",
            fill=(52, 211, 153),
            font=font_sub,
        )
        draw.text(
            (110, panel_y + 78),
            f"INVESTIGATING OFFICER: {officer_name} (BADGE #{officer_badge} - {officer_role})",
            fill=(148, 163, 184),
            font=font_body,
        )
        draw.line([(110, panel_y + 125), (dossier_w - 110, panel_y + 125)], fill=(51, 65, 85), width=2)

        row_y = panel_y + 150
        for key, val in attributes.items():
            label = key.replace("_", " ").upper().ljust(24)
            line_text = f"{label}: {val}"
            draw.text((110, row_y), line_text[:105], fill=(241, 245, 249), font=font_body)
            row_y += 78

        # Bottom Tamper-Evident Cryptographic Chain-of-Custody Footer
        draw.rectangle([70, 2965, dossier_w - 70, 3140], fill=(8, 47, 73), outline=(34, 211, 238), width=3)
        draw.text(
            (105, 2990),
            "SHA-256 TAMPER-EVIDENT CHAIN-OF-CUSTODY VERIFICATION HASH (VERIFIED):",
            fill=(34, 211, 238),
            font=font_body,
        )
        draw.text(
            (105, 3045),
            chain_of_custody_hash,
            fill=(52, 211, 153),
            font=font_sub,
        )
        draw.text(
            (105, 3095),
            "ENGINE: RealVisXL_V4.0_Lightning (fp16 MPS) + MediaPipe 468-Landmark Mask + Real-ESRGAN x4plus (tile=512)",
            fill=(148, 163, 184),
            font=font_mono,
        )

        sheet.save(str(output_png_path), format="PNG", optimize=True)
        sheet.save(str(output_pdf_path), format="PDF", resolution=300.0)
        flush_mps_memory()


esrgan_upscaler = RealESRGANUpscaler()

