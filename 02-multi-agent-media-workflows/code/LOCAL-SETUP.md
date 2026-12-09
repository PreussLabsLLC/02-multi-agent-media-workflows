# Module 2.1 local image and video setup

For the M6-only Homework 2 workflow, see the [current README](README.md). The notes below document the prior split setup.

The M6 Mac mini runs [sana-server.py](sana-server.py) on port 8001 in the `ai-studio` Conda environment. The server loads `Efficient-Large-Model/Sana_1600M_1024px_diffusers` from `/Volumes/BadSea/HuggingFace/hub` and uses MPS with FP16. Omitted or null negative prompts are passed to SANA as an empty string.

In the local `.env` beside [gen.py](gen.py), set the server base URL.

```dotenv
IMAGE_ENDPOINT=http://m6.lan:8001
IMAGE_MODEL=Efficient-Large-Model/Sana_1600M_1024px_diffusers
VIDEO_ENDPOINT=http://z890.lan:8002
VIDEO_MODEL=Wan-AI/Wan2.2-TI2V-5B-Diffusers
```

Check readiness with `curl -fsS http://m6.lan:8001/health`. The course client sends `POST /v1/images/generations` and reads the base64 PNG from `data[0].b64_json`. The local server already supports this contract, so compatibility required no client or server edits.

From this directory, run the course example using the repository’s Python environment, which has `python-dotenv`, `requests`, and Pillow installed.

```bash
../../.venv/bin/python - <<'PY'
import os

import dotenv
from gen import ImageGenerator

dotenv.load_dotenv(".env")
generator = ImageGenerator(
    os.environ["IMAGE_ENDPOINT"],
    "Efficient-Large-Model/Sana_1600M_1024px_diffusers",
)
print(generator.generate_image_tool("a desk lamp, a person working from home, dusk"))
PY
```

The verified run returned HTTP 200 and saved a 1024 × 1024 RGB PNG under `out/quickstart/` using 20 steps and seed 7. Server generation took 16.66 s, client time was 16.90 s, and MPS driver memory was 13.74 GiB after generation.

## Image-to-video smoke test

Use these generator instances for lessons 2.1 and 2.2. After running the imports and `load_dotenv` above, run the following from this directory in `ai-studio`.

```python
from pathlib import Path

from PIL import Image
from gen import VideoGenerator, video_size

sana_generator = ImageGenerator(
    os.environ["IMAGE_ENDPOINT"], os.environ["IMAGE_MODEL"], size="1024x768"
)
wan_generator = VideoGenerator(os.environ["VIDEO_ENDPOINT"], os.environ["VIDEO_MODEL"])

seed_image = sana_generator.generate_image_tool("a desk lamp, a person working from home, dusk")
if not Path(seed_image).is_file():
    raise FileNotFoundError(seed_image)
with Image.open(seed_image) as image:
    if image.format != "PNG" or image.size != (1024, 768):
        raise ValueError(f"Unexpected keyframe format or dimensions: {image.format}, {image.size}")
    image.load()
if video_size(seed_image) != "640x480":
    raise ValueError("Expected a 640x480 video target")

video = wan_generator.generate_video_tool(
    "Slow camera push toward the glowing desk lamp at dusk", seed_image, 1.0, 16
)
print(video)
```

Request 1024 × 768 from SANA for this test. The running server returned a 640 × 1 PNG for a direct 640 × 480 request. The larger PNG and the 640 × 480 video share an exact 4:3 aspect ratio.

The LAN test produced a decodable H.264 MP4 with 17 frames at 16 fps. SANA took 15.61 s and the WAN request took 16.93 s. A one-off curl transport sent the multipart request built by `VideoGenerator`. Direct Python requests to Z890 returned `No route to host`, including for `/health`, while curl reached the server. Check direct reachability from the Python environment before running the lesson 2.2 agent.
