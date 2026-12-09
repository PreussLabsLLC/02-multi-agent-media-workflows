
import time
import torch

from PIL import Image
from diffusers import WanImageToVideoPipeline
from diffusers.utils import export_to_video

MODEL = "Wan-AI/Wan2.2-TI2V-5B-Diffusers"

STEPS = 20
FRAMES = 81
WIDTH = 1024
HEIGHT = 576
FPS = 16


def memory():
    allocated = torch.cuda.memory_allocated() / 1024**3
    reserved = torch.cuda.memory_reserved() / 1024**3
    peak = torch.cuda.max_memory_allocated() / 1024**3

    return (
        f"CUDA: {allocated:.2f} GiB allocated, "
        f"{reserved:.2f} GiB reserved, "
        f"{peak:.2f} GiB peak"
    )


def progress(pipe, step, timestep, callback_kwargs):
    torch.cuda.synchronize()

    elapsed = time.perf_counter() - generation_start
    completed = step + 1
    eta = elapsed / completed * (STEPS - completed)

    print(
        f"Step {completed}/{STEPS} "
        f"elapsed={elapsed:.1f}s "
        f"ETA={eta:.1f}s | {memory()}",
        flush=True
    )

    return callback_kwargs

image = Image.open("sana-m6-1.png").convert("RGB")
image = image.resize((WIDTH, HEIGHT))

print("GPU:", torch.cuda.get_device_name(0))
print("Loading WAN...", flush=True)

t0 = time.perf_counter()

pipe = WanImageToVideoPipeline.from_pretrained(
    MODEL,
    dtype=torch.bfloat16,
    local_files_only=True,
    low_cpu_mem_usage=True,
    image_encoder=None,
    image_processor=None,
    transformer_2=None,
    boundary_ratio=None,
    expand_timesteps=True
)

pipe.vae.enable_tiling()
pipe.vae.enable_slicing()

pipe.to("cuda")
torch.cuda.synchronize()

print(f"Model loaded in {time.perf_counter()-t0:.1f}s")
print(memory(), flush=True)

image = Image.open("sana-m6-1.png").convert("RGB")
image = image.resize((WIDTH, HEIGHT))

torch.cuda.reset_peak_memory_stats()

generation_start = time.perf_counter()

frames = pipe(
    image=image,
    prompt="The robot slowly turns its head toward the camera",
    negative_prompt="blurry, distorted, flickering",
    height=HEIGHT,
    width=WIDTH,
    num_frames=FRAMES,
    num_inference_steps=STEPS,
    guidance_scale=5.0,
    generator=torch.Generator("cpu").manual_seed(7),
    callback_on_step_end=progress
).frames[0]

torch.cuda.synchronize()

print(
    f"Generation completed in "
    f"{time.perf_counter()-generation_start:.1f}s"
)
print(memory(), flush=True)

t0 = time.perf_counter()

export_to_video(frames, "wan-3090-test-81.mp4", fps=FPS)

print(f"MP4 encoded in {time.perf_counter()-t0:.1f}s")
