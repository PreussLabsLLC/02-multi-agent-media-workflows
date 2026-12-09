
import os
import time
import torch
from diffusers import SanaPipeline

os.environ["HF_HUB_OFFLINE"] = "1"

model_id = "Efficient-Large-Model/Sana_1600M_1024px_diffusers"

def memory():
    print(f"MPS allocated: "
          f"{torch.mps.current_allocated_memory()/1024**3:.2f} GiB")
    print(f"MPS driver:    "
          f"{torch.mps.driver_allocated_memory()/1024**3:.2f} GiB")

print("Loading SANA...")
t0 = time.perf_counter()

pipe = SanaPipeline.from_pretrained(
    model_id,
    torch_dtype=torch.float16,
    local_files_only=True
)

pipe.to("mps")
torch.mps.synchronize()

print(f"Model loaded in {time.perf_counter()-t0:.1f} s")
memory()

prompt = "A small robot sitting at a computer desk, cinematic lighting"

for i in range(2):
    t0 = time.perf_counter()

    image = pipe(
        prompt=prompt,
        height=1024,
        width=1024,
        num_inference_steps=20,
        guidance_scale=4.5,
        generator=torch.Generator("cpu").manual_seed(7)
    ).images[0]

    torch.mps.synchronize()
    elapsed = time.perf_counter()-t0

    image.save(f"sana-m6-{i}.png")
    print(f"Image {i}: {elapsed:.2f} s")
    memory()

