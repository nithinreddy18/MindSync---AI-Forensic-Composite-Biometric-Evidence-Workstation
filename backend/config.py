import gc
import os
from pathlib import Path
from typing import Any
from dotenv import load_dotenv

try:
    import torch
except ImportError:
    torch = None  # type: ignore[assignment]

load_dotenv(Path(__file__).resolve().parent / ".env")

BASE_DIR = Path(__file__).resolve().parent


class Settings:
    """Centralized configuration for hardware-adaptive SDXL Lightning, Cloud Serverless SDXL, and AI Model Stack."""

    # LLM Interviewer
    GROQ_API_KEY: str = os.getenv("GROQ_API_KEY", "")
    GROQ_MODEL: str = os.getenv("GROQ_MODEL", "qwen/qwen3.8-27b")
    OLLAMA_BASE_URL: str = os.getenv("OLLAMA_BASE_URL", "http://localhost:11434")
    OLLAMA_MODEL: str = os.getenv("OLLAMA_MODEL", "llama3.2:3b")

    # Hardware Accelerator / Cloud Device Detection
    PREFERRED_DEVICE: str = os.getenv("DEVICE", "auto")
    ENABLE_SDXL_AUTOLOAD: bool = os.getenv("ENABLE_SDXL_AUTOLOAD", "true").lower() in ("1", "true", "yes")
    FORCE_LOCAL_SDXL_DOWNLOAD: bool = os.getenv("FORCE_LOCAL_SDXL_DOWNLOAD", "false").lower() in ("1", "true", "yes")
    HF_TOKEN: str = os.getenv("HF_TOKEN", "")
    ENABLE_CLOUD_SDXL_FALLBACK: bool = os.getenv("ENABLE_CLOUD_SDXL_FALLBACK", "true").lower() in ("1", "true", "yes")

    @property
    def DEVICE(self) -> str:
        if torch is not None:
            if hasattr(torch.backends, "mps") and torch.backends.mps.is_available():
                return "mps"
            if torch.cuda.is_available():
                return "cuda"
        return "cpu"

    @property
    def TORCH_DTYPE(self) -> Any:
        if torch is None:
            return None
        if self.DEVICE in ("mps", "cuda"):
            return torch.float16
        return torch.float32

    # SDXL Lightning & LoRA Stack
    SDXL_MODEL_ID: str = os.getenv("SDXL_MODEL_ID", "SG161222/RealVisXL_V4.0_Lightning")
    LORA_REPO_ID: str = os.getenv("LORA_REPO_ID", "ostris/crayon_style_lora_sdxl")
    LORA_WEIGHT_NAME: str = os.getenv("LORA_WEIGHT_NAME", "crayons_v1_sdxl.safetensors")
    DEFAULT_LORA_SCALE: float = float(os.getenv("DEFAULT_LORA_SCALE", "0.75"))
    SDXL_NUM_STEPS: int = int(os.getenv("SDXL_NUM_STEPS", "6"))
    SDXL_GUIDANCE_SCALE: float = float(os.getenv("SDXL_GUIDANCE_SCALE", "1.5"))
    INPAINT_STRENGTH: float = float(os.getenv("INPAINT_STRENGTH", "0.65"))
    SLIDER_INPAINT_STRENGTH: float = float(os.getenv("SLIDER_INPAINT_STRENGTH", "0.45"))

    # Real-ESRGAN x4plus Stack
    ESRGAN_WEIGHTS_URL: str = os.getenv(
        "ESRGAN_WEIGHTS_URL",
        "https://github.com/xinntao/Real-ESRGAN/releases/download/v0.1.0/RealESRGAN_x4plus.pth",
    )
    ESRGAN_TILE_SIZE: int = int(os.getenv("ESRGAN_TILE_SIZE", "512"))
    ESRGAN_TILE_PAD: int = int(os.getenv("ESRGAN_TILE_PAD", "10"))

    # Storage & Database
    _raw_db_url: str = os.getenv("DATABASE_URL", "")
    _raw_output_dir: str = os.getenv("OUTPUT_DIR", "")
    _raw_weights_dir: str = os.getenv("WEIGHTS_DIR", "")

    @property
    def DATABASE_URL(self) -> str:
        if self._raw_db_url and not self._raw_db_url.startswith("sqlite:///./"):
            return self._raw_db_url
        return f"sqlite:///{(BASE_DIR / 'forensic_cases.db').as_posix()}"

    @property
    def OUTPUT_DIR(self) -> Path:
        if self._raw_output_dir:
            p = Path(self._raw_output_dir)
            return p.resolve() if p.is_absolute() else (BASE_DIR / p).resolve()
        return (BASE_DIR / "outputs").resolve()

    @property
    def WEIGHTS_DIR(self) -> Path:
        if self._raw_weights_dir:
            p = Path(self._raw_weights_dir)
            return p.resolve() if p.is_absolute() else (BASE_DIR / p).resolve()
        return (BASE_DIR / "weights").resolve()

    def ensure_dirs(self) -> None:
        self.OUTPUT_DIR.mkdir(parents=True, exist_ok=True)
        (self.OUTPUT_DIR / "sketches").mkdir(parents=True, exist_ok=True)
        (self.OUTPUT_DIR / "photos").mkdir(parents=True, exist_ok=True)
        (self.OUTPUT_DIR / "masks").mkdir(parents=True, exist_ok=True)
        (self.OUTPUT_DIR / "exports").mkdir(parents=True, exist_ok=True)
        self.WEIGHTS_DIR.mkdir(parents=True, exist_ok=True)


settings = Settings()
settings.ensure_dirs()


def flush_mps_memory() -> None:
    """
    Strictly flushes Apple Silicon Metal (MPS) unified memory cache and runs Python GC
    after every SDXL generation, inpainting pass, or Real-ESRGAN upscale.
    """
    gc.collect()
    if torch is None:
        return
    if hasattr(torch.backends, "mps") and torch.backends.mps.is_available():
        try:
            torch.mps.empty_cache()
        except Exception:
            pass
    elif torch.cuda.is_available():
        try:
            torch.cuda.empty_cache()
        except Exception:
            pass

