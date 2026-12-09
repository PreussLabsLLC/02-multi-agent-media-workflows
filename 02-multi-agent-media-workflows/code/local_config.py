"""M6 workflow configuration. Local settings come from the process environment."""

import os
import tempfile
from pathlib import Path
from urllib.parse import urlsplit

OLLAMA_URL = os.getenv("OLLAMA_URL", os.getenv("LOCAL_LLM_URL", "http://127.0.0.1:11434/v1")).rstrip("/")
OLLAMA_API = OLLAMA_URL.removesuffix("/v1") + "/api"
AGENT_MODEL = os.getenv("LOCAL_AGENT_MODEL", "gpt-oss:20b")
JUDGE_MODEL = os.getenv("LOCAL_JUDGE_MODEL", "qwen3-vl:4b")
JUDGE_MAX_TOKENS = int(os.getenv("LOCAL_JUDGE_MAX_TOKENS", "4096"))
SANA_URL = os.getenv("SANA_URL", "http://127.0.0.1:8001").rstrip("/")
VIDEO_URL = os.getenv("VIDEO_URL", "http://127.0.0.1:8002").rstrip("/")
SANA_MODEL = os.getenv("LOCAL_SANA_MODEL", "Efficient-Large-Model/Sana_1600M_1024px_diffusers")
WAN_MODEL = os.getenv("LOCAL_WAN_MODEL", "Wan-AI/Wan2.2-TI2V-5B-Diffusers")
VIDEO_BACKEND = os.getenv("LOCAL_VIDEO_BACKEND", "wan")
VIDEO_PROFILE = os.getenv("LOCAL_VIDEO_PROFILE", "short")
HF_HOME = os.getenv("HF_HOME", os.getenv("SANA_HF_HOME", "/Volumes/BadSea/HuggingFace"))
GPU_HOURLY_RATE = float(os.getenv("LOCAL_GPU_HOURLY_RATE", "0.97"))
MEMORY_LOCK = Path(os.getenv("LOCAL_MEMORY_LOCK", str(Path(tempfile.gettempdir()) / f"ai-studio-{os.getuid()}.lock")))
MANAGED_DIFFUSION = os.getenv("LOCAL_MANAGED_DIFFUSION") == "1"
KEYFRAME_SIZE = (832, 480)
SEED = 7
IMAGE_STEPS = int(os.getenv("LOCAL_IMAGE_STEPS", "20"))

# Wan uses 4k+1 frames and 16-pixel alignment. Keep its shortest profile
# small enough to diagnose memory pressure and encoding independently.
VIDEO_PROFILES = {
    "smoke": dict(size="512x288", num_frames=9, fps=16, num_inference_steps=2),
    "short": dict(size="512x288", num_frames=17, fps=16, num_inference_steps=20),
    "card": dict(size="640x368", num_frames=33, fps=16, num_inference_steps=20),
}


def loopback_address(url):
    address = urlsplit(url)
    if address.scheme != "http" or address.hostname not in {"localhost", "127.0.0.1", "::1"}:
        raise ValueError(f"Expected a loopback HTTP URL, got {url!r}")
    if address.username or address.password:
        raise ValueError("Local service URLs must not contain credentials")
    return address.hostname, address.port or 80


def video_request(prompt):
    if VIDEO_BACKEND != "wan":
        raise ValueError(f"Unavailable video backend {VIDEO_BACKEND!r}; use wan")
    if VIDEO_PROFILE not in VIDEO_PROFILES:
        raise ValueError(f"Unknown video profile {VIDEO_PROFILE!r}; choose from {', '.join(VIDEO_PROFILES)}")
    return dict(kind="video", prompt=prompt, seed=SEED, **VIDEO_PROFILES[VIDEO_PROFILE])
