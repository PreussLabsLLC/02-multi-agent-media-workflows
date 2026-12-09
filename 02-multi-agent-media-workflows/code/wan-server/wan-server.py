import base64
import binascii
import gc
import io
import time
import tempfile
from pathlib import Path
from contextlib import asynccontextmanager

import torch
import uvicorn
from PIL import Image, ImageOps
from fastapi import FastAPI, File, Form, UploadFile, HTTPException
from fastapi.responses import Response
from diffusers import WanImageToVideoPipeline
from diffusers.utils import export_to_video

from pydantic import BaseModel, Field, ValidationError
from starlette.concurrency import run_in_threadpool

from gpu_job_manager import GPUJobManager, install_job_routes

# The MPS launcher supplies these settings before the shared routes are built.
MODEL, DEVICE, slot, BIND = globals().get(
    "SERVER_SETTINGS", ("Wan-AI/Wan2.2-TI2V-5B-Diffusers", "cuda", None, ("0.0.0.0", 8002)),
)
pipe = None


def memory():
    if DEVICE == 'mps':
        return f'MPS driver={torch.mps.driver_allocated_memory()/1024**3:.2f} GiB'
    return (f'CUDA allocated={torch.cuda.memory_allocated()/1024**3:.2f} GiB, '
            f'reserved={torch.cuda.memory_reserved()/1024**3:.2f} GiB, '
            f'peak={torch.cuda.max_memory_allocated()/1024**3:.2f} GiB')


def load_model():
    global pipe
    print('GPU:', DEVICE, flush=True)
    print('Loading WAN...', flush=True)
    start = time.perf_counter()
    pipeline = WanImageToVideoPipeline.from_pretrained(
        MODEL, dtype=torch.bfloat16, local_files_only=True,
        low_cpu_mem_usage=True, image_encoder=None, image_processor=None,
        transformer_2=None, boundary_ratio=None, expand_timesteps=True,
    )
    pipeline.vae.enable_tiling()
    pipeline.vae.enable_slicing()
    pipeline.to(DEVICE)
    getattr(torch, DEVICE).synchronize()
    print(f'Model loaded in {time.perf_counter()-start:.1f}s | {memory()}', flush=True)
    pipe = pipeline


def unload_model():
    global pipe
    pipe = None
    gc.collect()
    getattr(torch, DEVICE).synchronize()
    getattr(torch, DEVICE).empty_cache()


@asynccontextmanager
async def lifespan(app):
    app.state.gpu = GPUJobManager('wan', DEVICE, load_model, unload_model, execute_job, slot=slot)
    try:
        yield
    finally:
        await run_in_threadpool(app.state.gpu.close)


app = FastAPI(title='Local WAN 2.2 Server', lifespan=lifespan)


@app.get('/health')
async def health():
    return {'status': 'ok', 'model': MODEL, 'busy': app.state.gpu.status()['busy']}


class VideoRequest(BaseModel, extra='forbid'):
    prompt: str
    model: str = ''
    size: str = '1024x576'
    num_frames: int = 81
    fps: int = 16
    num_inference_steps: int = 20
    guidance_scale: float = 5.0
    guidance_scale_2: float | None = None
    flow_shift: float | None = None
    boundary_ratio: float | None = None
    seed: int = 7
    negative_prompt: str = 'blurry, distorted, flickering'

    def dimensions(self):
        size, num_frames, fps, num_inference_steps = (
            self.size, self.num_frames, self.fps, self.num_inference_steps
        )
        try:
            width, height = map(int, size.lower().split('x'))
            if min(width, height) < 16 or width % 16 or height % 16:
                raise ValueError()
        except ValueError:
            raise HTTPException(422, 'size must be WIDTHxHEIGHT, divisible by 16')
        if not 5 <= num_frames <= 81 or (num_frames - 1) % 4:
            raise HTTPException(422, 'num_frames must be 4k+1, between 5 and 81')
        if width * height > 1024 * 576 or not 1 <= fps <= 60 or not 1 <= num_inference_steps <= 50:
            raise HTTPException(422, 'Requested workload exceeds server limits')
        return width, height


class VideoJob(VideoRequest):
    kind: str
    image_b64: str = Field(max_length=24_000_000, repr=False)


def decode_image(data, dimensions):
    try:
        with Image.open(io.BytesIO(data)) as source:
            return ImageOps.fit(source.convert('RGB'), dimensions, method=Image.Resampling.LANCZOS)
    except (OSError, ValueError, Image.DecompressionBombError) as exc:
        raise HTTPException(422, 'Invalid input image') from exc


def validate_job(payload):
    try:
        request = VideoJob.model_validate(payload)
        data = base64.b64decode(request.image_b64, validate=True)
    except (ValidationError, binascii.Error, ValueError) as exc:
        raise HTTPException(422, 'Invalid video parameters or keyframe encoding') from exc
    if request.kind != 'video' or not request.prompt.strip():
        raise HTTPException(422, 'Expected kind=video and a nonblank prompt')
    dimensions = request.dimensions()
    params = VideoRequest.model_validate(request.model_dump(exclude={"kind", "image_b64"}))
    return (params, decode_image(data, dimensions), dimensions), 1


def infer(request, image, dimensions, path, check_cancelled=None):
    width, height = dimensions
    # Preserve the course's legacy WAN parameter mapping for the local TI2V model.
    guidance = 5.0 if request.guidance_scale == 1.0 else request.guidance_scale
    if DEVICE == "cuda":
        torch.cuda.reset_peak_memory_stats()
    start = time.perf_counter()

    def progress(pipeline, step, timestep, callback_kwargs):
        getattr(torch, DEVICE).synchronize()
        if check_cancelled:
            check_cancelled()
        elapsed = time.perf_counter() - start
        done = step + 1
        eta = elapsed / done * (request.num_inference_steps - done)
        print(f'Step {done}/{request.num_inference_steps} elapsed={elapsed:.1f}s ETA={eta:.1f}s | {memory()}', flush=True)
        return callback_kwargs

    try:
        try:
            with torch.inference_mode():
                frames = pipe(
                    image=image, prompt=request.prompt, negative_prompt=request.negative_prompt,
                    width=width, height=height, num_frames=request.num_frames,
                    num_inference_steps=request.num_inference_steps, guidance_scale=guidance,
                    generator=torch.Generator('cpu').manual_seed(request.seed),
                    callback_on_step_end=progress,
                ).frames[0]
        finally:
            getattr(torch, DEVICE).synchronize()
        elapsed = time.perf_counter() - start
        if check_cancelled:
            check_cancelled()
        export_to_video(frames, str(path), fps=request.fps, macro_block_size=16)
        return elapsed
    except torch.cuda.OutOfMemoryError as exc:
        torch.cuda.empty_cache()
        raise HTTPException(503, 'CUDA out of memory; reduce size or frames') from exc


def execute_job(payload, directory, check_cancelled, completed_item):
    request, image, dimensions = payload
    seconds = infer(request, image, dimensions, directory / 'video.mp4', check_cancelled)
    completed_item(seconds)
    return ['video.mp4']


install_job_routes(app, validate_job, MODEL)


@app.post('/v1/videos/sync')
def generate(
    input_reference: UploadFile = File(...),
    prompt: str = Form(...),
    model: str = Form(''),
    size: str = Form('1024x576'),
    num_frames: int = Form(81),
    fps: int = Form(16),
    num_inference_steps: int = Form(20),
    guidance_scale: float = Form(5.0),
    guidance_scale_2: float | None = Form(None),
    flow_shift: float | None = Form(None),
    boundary_ratio: float | None = Form(None),
    seed: int = Form(7),
    negative_prompt: str = Form('blurry, distorted, flickering'),
):
    request = VideoRequest(
        prompt=prompt, model=model, size=size, num_frames=num_frames, fps=fps,
        num_inference_steps=num_inference_steps, guidance_scale=guidance_scale,
        guidance_scale_2=guidance_scale_2, flow_shift=flow_shift, boundary_ratio=boundary_ratio,
        seed=seed, negative_prompt=negative_prompt,
    )
    dimensions = request.dimensions()
    image = decode_image(input_reference.file.read(), dimensions)

    def operation():
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / 'video.mp4'
            infer(request, image, dimensions, path)
            return Response(content=path.read_bytes(), media_type='video/mp4')

    return app.state.gpu.run_sync(operation)


if __name__ == '__main__':
    host, port = BIND
    uvicorn.run(app, host=host, port=port, workers=1)
