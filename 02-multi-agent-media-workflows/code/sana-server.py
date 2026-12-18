import base64
import gc
import io
import time
from contextlib import asynccontextmanager

import torch
import uvicorn
from diffusers import SanaPipeline
from fastapi import FastAPI, HTTPException
from pydantic import BaseModel, Field, ValidationError, field_validator
from starlette.concurrency import run_in_threadpool

from gpu_job_manager import GPUJobManager, install_job_routes
from local_config import MANAGED_DIFFUSION, SANA_MODEL, SANA_URL, loopback_address
from local_memory import diffusion_slot

MODEL = SANA_MODEL
DEVICE = "mps"
PORT = 8001
pipe = None


def load_model(model=MODEL):
    global pipe
    pipeline = SanaPipeline.from_pretrained(model, dtype=torch.float16, local_files_only=True)
    pipeline.to(DEVICE)
    torch.mps.synchronize()
    pipe = pipeline


def unload_model():
    global pipe
    pipe = None
    gc.collect()
    torch.mps.synchronize()
    torch.mps.empty_cache()


@asynccontextmanager
async def lifespan(app):
    app.state.gpu = GPUJobManager(
        "sana", DEVICE, load_model, unload_model, execute_job,
        slot=diffusion_slot if MANAGED_DIFFUSION else None,
    )
    try:
        yield
    finally:
        await run_in_threadpool(app.state.gpu.close)


app = FastAPI(title="SANA Local Inference", lifespan=lifespan)


class ImageRequest(BaseModel):
    prompt: str
    model: str = MODEL
    size: str = "1024x1024"
    n: int = 1
    response_format: str = "b64_json"
    num_inference_steps: int = 20
    guidance_scale: float = 4.5
    seed: int | None = None
    negative_prompt: str | None = ""


class ImageBatch(BaseModel, extra="forbid"):
    kind: str
    prompts: list[str] = Field(min_length=1, max_length=4)
    width: int = Field(gt=0)
    height: int = Field(gt=0)
    num_inference_steps: int = Field(default=20, gt=0)
    guidance_scale: float = 4.5
    seed: int | None = None
    negative_prompt: str | None = ""

    @field_validator("width", "height")
    @classmethod
    def aligned(cls, dimension):
        if dimension % 32:
            raise ValueError("Dimensions must be divisible by 32")
        return dimension

    @field_validator("prompts")
    @classmethod
    def nonblank(cls, prompts):
        if any(not prompt.strip() for prompt in prompts):
            raise ValueError("Prompts must be nonblank")
        return prompts


def validate_job(request):
    try:
        batch = ImageBatch.model_validate(request)
    except ValidationError as exc:
        raise HTTPException(422, str(exc)) from exc
    if batch.kind != "images":
        raise HTTPException(422, "Expected kind=images")
    return batch, len(batch.prompts)


def infer(req, width, height, check_cancelled=None):
    started = time.perf_counter()
    generator = torch.Generator("cpu")
    if req.seed is None:
        generator.seed()
    else:
        generator.manual_seed(req.seed)

    def on_step_end(pipeline, step, timestep, callback_kwargs):
        check_cancelled()
        return callback_kwargs

    callbacks = {"callback_on_step_end": on_step_end} if check_cancelled else {}
    try:
        with torch.inference_mode():
            image = pipe(
                prompt=req.prompt, negative_prompt=req.negative_prompt or "",
                width=width, height=height, num_inference_steps=req.num_inference_steps,
                guidance_scale=req.guidance_scale, generator=generator,
                # Aligned inputs can run at their exact size, bypassing the bin resize.
                use_resolution_binning=bool(width % 32 or height % 32), **callbacks,
            ).images[0]
    finally:
        torch.mps.synchronize()
    if image.size != (width, height):
        image = image.resize((width, height))
    return image, time.perf_counter() - started


def execute_job(batch, directory, check_cancelled, completed_item):
    artifacts = []
    params = batch.model_dump(exclude={"kind", "prompts", "width", "height", "seed"})
    for i, prompt in enumerate(batch.prompts):
        check_cancelled()
        seed = None if batch.seed is None else batch.seed + i
        request = ImageRequest(prompt=prompt, seed=seed, **params)
        image, seconds = infer(request, batch.width, batch.height, check_cancelled)
        name = f"image-{i}.png"
        image.save(directory / name, format="PNG")
        artifacts.append(name)
        completed_item(seconds)
    return artifacts


install_job_routes(app, validate_job, MODEL)


@app.get("/health")
async def health():
    return {"status": "ready", "model": MODEL, "device": DEVICE}


@app.post("/v1/images/generations")
def generate(req: ImageRequest):
    try:
        width, height = map(int, req.size.split("x"))
        if width <= 0 or height <= 0:
            raise ValueError()
    except ValueError:
        raise HTTPException(400, "Invalid image size")
    if req.n != 1:
        raise HTTPException(400, "Only n=1 is supported")
    if req.response_format != "b64_json":
        raise HTTPException(400, "Only b64_json is supported")

    metrics = {}

    def operation():
        image, generation_s = infer(req, width, height)
        buffer = io.BytesIO()
        image.save(buffer, format="PNG")
        metrics["generation_s"] = generation_s
        return {
            "created": int(time.time()),
            "data": [{"b64_json": base64.b64encode(buffer.getvalue()).decode("ascii")}],
            "local": metrics,
        }

    return app.state.gpu.run_sync(operation, metrics=metrics)


if __name__ == "__main__":
    host, port = loopback_address(SANA_URL) if MANAGED_DIFFUSION else ("0.0.0.0", PORT)
    uvicorn.run(app, host=host, port=port, workers=1)
