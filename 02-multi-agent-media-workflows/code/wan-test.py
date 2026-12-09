
import time
import torch
from PIL import Image
from diffusers import WanImageToVideoPipeline
from diffusers.utils import export_to_video

MODEL = "Wan-AI/Wan2.2-TI2V-5B-Diffusers"
STEPS = 20
FRAMES = 17
WIDTH = 512
HEIGHT = 512
FPS = 16

def memory():
    allocated = torch.mps.current_allocated_memory() / 1024**3
    driver = torch.mps.driver_allocated_memory() / 1024**3
    return f"MPS: {allocated:.2f} GiB allocated, {driver:.2f} GiB driver"

def progress(pipe, step, timestep, callback_kwargs):
    torch.mps.synchronize()
    elapsed = time.perf_counter() - generation_start
    completed = step + 1
    eta = elapsed / completed * (STEPS - completed)

    print(
        f"Step {completed:2d}/{STEPS} "
        f"({100 * completed / STEPS:5.1f}%) "
        f"elapsed={elapsed:.1f}s "
        f"ETA={eta:.1f}s | {memory()}",
        flush=True
    )

    return callback_kwargs

print("Loading WAN 2.2 TI2V 5B...", flush=True)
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

pipe.to("mps")
torch.mps.synchronize()

print(f"Model loaded in {time.perf_counter()-t0:.1f}s")
print(memory())

image = Image.open("sana-m6-1.png").convert("RGB")
image = image.resize((WIDTH, HEIGHT))

print("Generating video...", flush=True)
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

torch.mps.synchronize()

print(f"Generation completed in "
      f"{time.perf_counter()-generation_start:.1f}s")
print(memory())

print("Encoding MP4...")
t0 = time.perf_counter()

export_to_video(frames, "wan-m6-test.mp4", fps=FPS)

print(f"Encoding completed in {time.perf_counter()-t0:.1f}s")
print("Saved wan-m6-test.mp4")

