"""Run the existing WAN HTTP API with the Apple Silicon TI2V pipeline."""

import runpy
from pathlib import Path

from local_config import VIDEO_URL, WAN_MODEL, loopback_address
from local_memory import diffusion_slot


if __name__ == "__main__":
    runpy.run_path(
        str(Path(__file__).with_name("wan-server") / "wan-server.py"),
        init_globals={"SERVER_SETTINGS": (WAN_MODEL, "mps", diffusion_slot, loopback_address(VIDEO_URL))},
        run_name="__main__",
    )
