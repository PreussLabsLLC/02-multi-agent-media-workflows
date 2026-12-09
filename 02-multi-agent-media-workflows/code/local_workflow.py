"""Run a finite local diffusion Job and account for its active time."""

from datetime import datetime
from pathlib import Path

from gpu_utils import add_cost
from local_config import GPU_HOURLY_RATE, IMAGE_STEPS, KEYFRAME_SIZE, SEED
from local_serverless import FINAL, Job


def image_batch_request(prompts, size=KEYFRAME_SIZE):
    width, height = size
    return dict(
        kind="images", prompts=prompts, width=width, height=height,
        seed=SEED, num_inference_steps=IMAGE_STEPS,
    )


def run_job(model, request, *, keyframe=None, destination=Path("out/jobs"), jobs=None):
    kind = request["kind"]
    name = f"{kind}-{datetime.now():%Y%m%d-%H%M%S-%f}"
    job = Job(name, model, request, keyframe=keyframe).create()
    if jobs is not None:
        jobs.append(job)
    try:
        try:
            job.wait(interval=1)
        finally:
            if job.status not in FINAL:
                job.cancel().wait(interval=1)
            if job.status in FINAL:
                metrics = job.record["local"]["metrics"]
                seconds = metrics["active_s"]
                add_cost(f"{kind} job {job.id[-6:]}", seconds, GPU_HOURLY_RATE,
                         gen_s=metrics["generation_s"])
        if job.status != "COMPLETED":
            raise RuntimeError(f"Job {job.id} ended {job.status}: {job.record['status']['state_details']}")
        paths = job.download_results(destination / name)
        cost = seconds / 3600 * GPU_HOURLY_RATE
        print(f"{kind} Job active {seconds:.2f} s, estimated ${cost:.4f} total, ${cost / len(paths):.4f} per artifact")
        return paths
    finally:
        if jobs is None and job.status in FINAL:
            job.delete()
