# Codex conversation

## User

read module3.md

## Assistant

I’ll find `module3.md` and read it.

## Activity

    $ find . -iname module3.md -exec wc -l {} \;
         221 ./module3.md
    ✓ • 176ms

## Activity

    $ cat module3.md
    # Module 3 — Local Batch Media Generation at Scale
    
    ## Objective
    
    Adapt the DataTalksClub `03-batch-media-generation-at-scale` module to execute entirely on our local Apple M6 workstation, without requiring Nebius, cloud GPUs or S3 storage.
    
    Preserve the educational objectives and original course architecture as closely as possible.
    
    ## Current project status
    
    - Repository: `production-ai-agents-for-media-generation`
    - Branch: `main`
    - Upstream remote: `origin` (DataTalksClub)
    - Personal remote: `personal` (PreussLabsLLC)
    - Latest upstream changes have been merged.
    - Module 2 notebook conflicts have been resolved and validated.
    - Existing local media generation infrastructure must be preserved.
    - Module 3 has not yet been adapted.
    
    ## Available infrastructure
    
    Inspect and reuse our existing implementations:
    
    - `local_serverless.py`
    - `local_agent_utils.py`
    - `sana-server.py`
    - `wan-server.py`
    - Local LLM and vision judge configurations
    - Module 2 notebook adaptations
    
    Do not create redundant infrastructure if the existing implementation can be extended.
    
    ## Hardware and software environment
    
    - Apple M6 with 32 GB unified memory
    - macOS
    - Conda environment: `ai-studio`
    - PyTorch with MPS acceleration
    - MLX and mflux
    - Ollama for local LLM inference
    - Hugging Face cache: `/Volumes/BadSea/HuggingFace`
    - Prefer cached models and offline operation.
    - RTX 3090 workstation is currently unavailable.
    - Do not require Docker or external cloud services.
    
    ## Verified image generation benchmarks
    
    Both models were tested over 25 consecutive images.
    
    | Metric | SANA / MPS | Z-Image Turbo / MLX Q4 |
    |---|---:|---:|
    | Model loading | 207.21 s | 2.24 s |
    | First image | 16.60 s | 78.65 s |
    | Warm generation | 16.27 s | 39.79 s |
    | Projected 200 images | 0.96 h | 2.21 h |
    | Allocated compute cost | $0.93 | $2.14 |
    
    SANA also demonstrated greater visual variation between seeds.
    
    Selected production model:
    
    `Efficient-Large-Model/Sana_1600M_1024px_diffusers`
    
    Benchmark configuration:
    
    - Resolution: 1024 × 1024
    - Inference steps: 20
    - Guidance scale: 4.5
    - Device: MPS
    - Precision: float16
    
    Use SANA as the default image generation backend. Verify the benchmark configuration against the existing scripts.
    
    ## Phase 1 — Analyze the upstream implementation
    
    Before making changes, inspect the entire Module 3 directory, its README, homework instructions, notebooks and supporting Python modules.
    
    Identify:
    
    - Nebius job submission and lifecycle management
    - Job status polling and terminal states
    - Spot preemption detection and retry behavior
    - Existing checkpointing and reconciliation mechanisms
    - S3 dependencies and artifact persistence
    - Pydantic models and Pydantic AI integration
    - Batch partitioning and concurrency controls
    - Quality evaluation and judge workflows
    - Cost accounting and homework metrics
    
    Determine which components can be reused unchanged and which require local adapters.
    
    Pay particular attention to how the original implementation distinguishes failed infrastructure jobs from successfully completed individual media records.
    
    Produce an analysis and implementation plan before modifying source files.
    
    ## Phase 2 — Local execution architecture
    
    Subject to approval of Phase 1, extend the existing local compatibility layer to support batch jobs.
    
    The preferred architecture is:
    
        Module 3 notebook
            |
        Local Nebius-compatible job interface
            |
        Persistent job queue
            |
        Single SANA inference worker
            |
        Local artifact storage and checkpoints
    
    Separate logical job lifecycles from the lifetime of the inference model.
    
    SANA takes approximately 207 seconds to load but only 16.27 seconds to generate an image. Avoid reloading the model for every logical batch.
    
    Support multiple queued logical jobs while limiting actual GPU-intensive inference to one worker on the M6.
    
    Do not confuse queued jobs with concurrently executing GPU jobs when reporting metrics.
    
    ## Phase 3 — Job tracking and recovery
    
    Reuse the upstream job states and interfaces wherever practical.
    
    Track logical jobs, execution attempts and individual media records separately.
    
    Implement durable checkpointing so that:
    
    - Completed illustrations survive worker termination.
    - Restarting the application restores job state.
    - Interrupted jobs can be resubmitted.
    - Only missing or invalid artifacts are generated.
    - Previously completed valid illustrations are never unnecessarily regenerated.
    - Changed prompts, seeds or model configurations cannot accidentally reuse stale artifacts.
    - Failed tasks have bounded retry counts.
    - Errors and execution attempts remain observable.
    
    Use atomic artifact publication through temporary files and rename operations.
    
    Prefer the upstream persistence approach if it can be adapted cleanly to the local filesystem. Consider SQLite only if additional durable state management is necessary.
    
    Keep reconciliation and recovery logic deterministic. Do not rely on an LLM agent to guarantee execution correctness.
    
    ## Phase 4 — Spot preemption emulation
    
    Implement a meaningful local equivalent of Spot GPU interruption.
    
    The test should:
    
    1. Submit a batch of 25 illustrations.
    2. Allow several illustrations to complete.
    3. Record SHA-256 fingerprints of completed artifacts.
    4. Terminate the actual worker process.
    5. Detect the interrupted execution.
    6. Restart or resubmit the job.
    7. Generate only outstanding illustrations.
    8. Verify that previously completed artifacts remain unchanged.
    9. Report recovery time, retry counts and regenerated artifact counts.
    
    Also distinguish graceful logical job cancellation from actual inference worker termination.
    
    ## Phase 5 — Quality evaluation
    
    Reuse the existing Module 2 local judge implementation wherever possible.
    
    Avoid keeping large language models, vision models and diffusion models resident simultaneously if this causes excessive unified memory pressure.
    
    Support separate generation and evaluation phases.
    
    Persist evaluation results so that completed reviews can also be resumed without unnecessary repetition.
    
    ## Phase 6 — Cost accounting
    
    Use our established allocated local compute rate:
    
    `$0.97/hour`
    
    This is a hardware cost allocation assumption, not an actual cloud bill.
    
    Track:
    
    - Model loading time
    - Active inference time
    - Total elapsed wall-clock time
    - Job attempts
    - Interrupted execution time
    - Recovery overhead
    - Quality evaluation time
    - Completed illustrations
    - Skipped existing illustrations
    - Regenerated illustrations
    - Peak concurrent executing jobs
    - Estimated total allocated compute cost
    
    Preserve the original homework metrics where applicable. Clearly identify local equivalents and do not fabricate Nebius Spot job statistics.
    
    ## Phase 7 — Validation
    
    Start with lightweight tests:
    
    - Notebook validation using nbformat
    - Python compilation and import verification
    - Job lifecycle tests using a mock generator
    - Checkpoint persistence tests
    - Worker interruption and recovery tests
    - Duplicate prevention tests
    - Small live SANA batch after approval
    
    Do not immediately launch the full 200-image workload.
    
    The full production run should only be started after the recovery mechanism has been validated.
    
    ## Constraints
    
    - Preserve all working Module 1 and Module 2 functionality.
    - Minimize changes to upstream course files.
    - Prefer adapters over wholesale rewrites.
    - Preserve the original Nebius execution option wherever practical.
    - Do not install dependencies or modify the Conda environment without approval.
    - Do not download large models without approval.
    - Do not execute expensive generation workloads without approval.
    - Do not commit or push changes without
    ✓ • 0ms

## Assistant

Read all 221 lines of `module3.md`.

The objective is to adapt Module 3 for entirely local execution on the Apple M6, preserving the upstream course architecture and existing Module 2 infrastructure.

Key requirements include:

- Single persistent SANA inference worker with queued logical jobs.
- Durable checkpoints and deterministic recovery.
- Actual worker termination tests to emulate Spot preemption.
- Resumable local quality evaluation.
- Compute cost accounting at $0.97/hour.
- Lightweight validation before live generation.

**The next step is Phase 1** — inspect the upstream implementation and produce an analysis and implementation plan for your approval before modifying source files.

No changes have been made.

The final line appears truncated at “Do not commit or push changes without”. I’ll treat that as requiring explicit approval.

## User

please go through phase 1 and report

## Assistant

I’ll trace how Module 3 submits jobs, saves individual results, and handles interruptions, then compare it with the local Module 2 code. I’ll keep Phase 1 read-only and report the proposed changes for approval.

## Activity

    $ ls; git status -sb; git ls-files '03-*' ; find . -name AGENTS.md
    01-consistent-media-generation-on-serverless-gpus
    02-multi-agent-media-workflows
    03-batch-media-generation-at-scale
    04-evaluation-observability-production
    LICENSE
    README.md
    cohorts
    course.yaml
    examples
    images
    learning-in-public.md
    merge.me
    module3.md
    projects
    pyproject.toml
    uv.lock
    ## main...personal/main
    ?? 01-consistent-media-generation-on-serverless-gpus/code/bak/
    ?? 02-multi-agent-media-workflows/code/bak/
    ?? 02-multi-agent-media-workflows/code/codex-resume
    ?? 02-multi-agent-media-workflows/code/sana-server.log
    ?? 02-multi-agent-media-workflows/code/wan-test.log
    ?? merge.me
    ?? module3.md
    03-batch-media-generation-at-scale/01-batch-jobs.md
    03-batch-media-generation-at-scale/02-spot-and-interruption.md
    03-batch-media-generation-at-scale/03-optimizing-cost.md
    03-batch-media-generation-at-scale/04-run-limits.md
    03-batch-media-generation-at-scale/README.md
    03-batch-media-generation-at-scale/RECORDING-NOTES.md
    03-batch-media-generation-at-scale/assets/batch-costs/k01.jpg
    03-batch-media-generation-at-scale/assets/batch-costs/k04.jpg
    03-batch-media-generation-at-scale/assets/batch-costs/recording.json
    03-batch-media-generation-at-scale/assets/run-limits/recording.json
    03-batch-media-generation-at-scale/code/batch_costs.py
    03-batch-media-generation-at-scale/code/batch_jobs.py
    03-batch-media-generation-at-scale/code/lesson_runs.py
    03-batch-media-generation-at-scale/code/limited_worker.py
    03-batch-media-generation-at-scale/code/limits_models.py
    03-batch-media-generation-at-scale/code/module2.py
    03-batch-media-generation-at-scale/code/nb-batch-costs.ipynb
    03-batch-media-generation-at-scale/code/nb-batch-jobs.ipynb
    03-batch-media-generation-at-scale/code/nb-run-limits.ipynb
    03-batch-media-generation-at-scale/code/nb-spot-resume.ipynb
    03-batch-media-generation-at-scale/code/pause_worker.py
    03-batch-media-generation-at-scale/code/run_limits.py
    03-batch-media-generation-at-scale/code/spot_resume.py
    03-batch-media-generation-at-scale/module.yaml
    ✓ • 0ms

## Activity

    $ find cohorts -iname '*03*' -o -iname '*3*home*'; cd 03-*; wc -l *.md code/*.py; cat README.md module.yaml; rg -n '^(class|def|async def|from |import )' code/*.py | sed 's/code\///'
    cohorts/2026/homework/03-batch-media-generation-at-scale
          71 01-batch-jobs.md
         111 02-spot-and-interruption.md
          58 03-optimizing-cost.md
          66 04-run-limits.md
          97 README.md
          59 RECORDING-NOTES.md
         453 code/batch_costs.py
         357 code/batch_jobs.py
          71 code/lesson_runs.py
          48 code/limited_worker.py
          61 code/limits_models.py
         121 code/module2.py
          28 code/pause_worker.py
         384 code/run_limits.py
         250 code/spot_resume.py
        2235 total
    <p align="center">
      <img src="../images/module-3-cover.png" alt="Module 3, Make it scale: Batch Media Generation at Scale. Run, recover, optimize, control: batch Jobs, Spot GPUs with resume, cost per usable output and run limits. You ship Homework 3: Factory Scale Challenge" width="100%">
    </p>
    
    # Module 3: Batch Media Generation at Scale
    
    In Module 1 you ran a worker over a list. In Module 2 you reviewed its pictures. Now split 25 orders across Spot GPUs, recover after an interruption, measure what each accepted picture costs, and decide when the worker should stop.
    
    The lessons build on the CLI and bucket from [1.4](../01-consistent-media-generation-on-serverless-gpus/04-serving-vs-batch.md), the cost formulas from [1.5](../01-consistent-media-generation-on-serverless-gpus/05-measuring-costs.md), the GPU Job tools from [2.3](../02-multi-agent-media-workflows/03-gpu-tools.md), and the image judge from [2.4](../02-multi-agent-media-workflows/04-judge-loop.md).
    
    > [!IMPORTANT]
    > Homework 3 works with one available Spot GPU. Run batches one at a time, or overlap them within your existing quota. [How to check quota](01-batch-jobs.md#quotas-set-how-many-jobs-run-at-once)
    
    > [!WARNING]
    > If you stop a notebook early, cancel any active Jobs with `nebius ai job cancel <job_ID>` and stop any Endpoints you started. Each lesson Job has a timeout. Lesson 3.4 adds a spending limit before submission and checks it again during the run.
    
    <p align="center">
      <img src="../images/diagram-batch-scale.png" alt="Records fan out to Spot GPU workers that save progress after each record. An interrupted worker returns its records to the queue. Each result is written once to object storage, with a cost report. An interrupted run resumes and skips records that are already done" width="100%">
    </p>
    
    ## Run from your own Nebius account
    
    Run JupyterLab on your laptop as in Module 2. Your local Nebius CLI selects the project that runs the GPU Jobs. Your storage credentials let the notebook read the pictures in that project’s bucket. Lessons 3.3 and 3.4 also use Token Factory to judge the pictures.
    
    **Already completed Modules 1 and 2 on this account?** Reuse the CLI profile and bucket from lesson 1.4 and the judge key from Module 2. [Start JupyterLab and check your account](#start-jupyterlab-and-check-your-account). If you only used the DevLab or browsed the bucket in the console, complete the laptop storage setup below. Module 3 reads the PNGs from Python.
    
    ### First time on this account
    
    1. **Connect your project and bucket.** Follow the [Module 1 CLI and bucket setup](../01-consistent-media-generation-on-serverless-gpus/04-serving-vs-batch.md#set-up-the-cli-and-the-bucket). Use the default Nebius CLI profile and check that `nebius config get parent-id` matches your project in the console. Configure the default AWS profile with `aws configure`, using your Nebius Object Storage access key, secret and bucket region. The notebook needs read/write access to the bucket, and the Job needs to mount it read/write. If the project has multiple subnets, set `NEBIUS_SUBNET_ID` to the one you want.
    2. **Connect the judge for paid runs of 3.3 and 3.4.** Follow the [Module 2 key setup](../02-multi-agent-media-workflows/02-agent.md) and put `NEBIUS_API_KEY` in your local `02-multi-agent-media-workflows/code/.env`. The judge reads this file before the kernel environment. **Check your account** prints the model your key can access and where the key came from. The bundled examples run without credentials.
    
    ### Start JupyterLab and check your account
    
    From the repository root, in the terminal with your course profile selected, run:
    
    ```bash
    export BUCKET="your-course-bucket"
    uv sync --extra notebooks
    uv run jupyter lab
    ```
    
    In the [3.1 notebook](code/nb-batch-jobs.ipynb), run **Check your account** first. Nothing is submitted until you run Emma’s submit cell.
    
    ### Replay your own run
    
    Lessons 3.1 and 3.2 open in live mode. Lessons 3.3 and 3.4 open on the free bundled example. For a paid run, set `LIVE = True` and choose your own `run_name`. After a kernel restart, use the same lesson, name, project and bucket on this computer to resume the unfinished run. Rerunning a submit cell reuses its Job receipt. To abandon a run, cancel its active Jobs before choosing a different name.
    
    Once the notebook saves its final summary for replay, the next live setup starts a new run. To replay your latest completed run, set `LIVE = False` and use the same name. Keep the local `code/runs/` folder. Choose a different name to keep another completed run available. If set, `COURSE_RUN_ID` overrides the notebook name. Leave it unset to use the notebook’s `run_name`, including `"course-example"`.
    
    ## What you will learn
    
    By the end of this module, you will be able to:
    
    * Submit a GPU Job, check its status and retrieve its output, then split a batch across parallel Jobs and track which records completed
    * Run batch work on Spot GPUs, save progress after each completed record, and resume an interrupted run without regenerating finished assets
    * Measure startup and generation costs, compare one record per Job with several records sharing one model load, and pick the configuration with the lowest cost per usable output at your quality bar
    * Set a spending limit, timeouts and a minimum acceptance rate, check that the run stops when a limit is breached, and report completion, failures, quality and cost
    
    The lesson workers use Sana on a Spot H100 (`gpu-h100-sxm`). They run the text and illustration steps on the first 25 rows of the [prepared Module 1 dataset](../01-consistent-media-generation-on-serverless-gpus/assets/kids.csv). Each live notebook writes its own `summary.json` under `runs/03-batch-media-generation-at-scale/<run-id>/` in the bucket and in its local run folder. The standard Module 1 worker writes per-step timings to `metrics_batch.json` when it finishes. The custom 3.4 worker reports progress through checkpoint files. The judge writes live traces under Module 3’s `code/runs/judge/`.
    
    ## Live run costs
    
    Lessons 3.1 and 3.2 open in live mode. Lessons 3.3 and 3.4 open on the free bundled replay. The following live estimates cover GPU time and, where applicable, review tokens. Check current rates for your region before starting a fresh run. [Spot prices](https://docs.nebius.com/signup-billing/spot-prices) · [Compute prices](https://docs.nebius.com/compute/resources/pricing)
    
    | Lesson | Live work | Estimated cost |
    |---|---|---|
    | 3.1 | Emma’s Job followed by two parallel Jobs | TODO(author): supply the measured wall time and estimated cost of the 3.1 live run. |
    | 3.2 | One interrupted Job and one recovery Job | TODO(author): supply the measured wall time and estimated cost of the 3.2 live run. |
    | 3.3 | 31 planned Jobs plus one recovery in the recording | About $3.03. [Recorded comparison](assets/batch-costs/recording.json) |
    | 3.4 | One Job supervised at five-picture checkpoints | About $0.10. [Recorded run](assets/run-limits/recording.json) |
    
    ## Lessons
    
    * [3.1 Batch Generation with Serverless Jobs](01-batch-jobs.md) · [Video](https://youtu.be/2REWYwhNM9A)
    * [3.2 Spot GPUs and Surviving Interruptions](02-spot-and-interruption.md) · [Video](https://youtu.be/TnQgeR1i8bo)
    * [3.3 Reducing Media Generation Costs](03-optimizing-cost.md) · [Video](https://youtu.be/MeqYnG0dGGE)
    * [3.4 Keeping Batch Runs Within Limits](04-run-limits.md) · [Video](https://youtu.be/ggbnwOyjosQ)
    
    ## Homework 3: Factory Scale Challenge
    
    ### From the lessons to the homework
    
    Use the same worker steps as lesson 3.1, `--step text --step illustration`, to draw one picture for each of the [200 homework orders](../examples/mediafactory/data/kids.csv). Prepare each order’s `wish`, `greeting` and `prompt` as text. Split the rows into groups that fit your Spot quota. One available GPU can run them in sequence.
    
    Interrupt one Job after it saves a few pictures. Give its replacement only the missing orders and use the worker’s output to show which IDs it drew. Voice and video are optional extensions after the illustration run.
    
    Choose and justify your own minimum acceptance rate. In 3.3, the judge passed only 12 of 25 pictures. Copying the 70% floor stops the recorded 3.4 run after five. Submit one homework `summary.json` covering all attempts, including elapsed time, total cost, review counts and proof of resume. The [homework instructions and summary template](../cohorts/2026/homework/03-batch-media-generation-at-scale/homework.md#summaryjson-template) define the fields and how to compute them.
    
    ## Capstone Step
    
    Run your own records through your capstone pipeline on 100 records (10 for video) with one interruption → resume. Keep `summary.json`: it is your capstone cost report. See [projects](../projects).
    
    # Community Notes
    
    Did you take notes? You can share them here:
    
    * Add your notes here!
    schema_version: 2
    content_id: 480e52fc-94c4-4790-a2af-9c8e1d735bbe
    title: "Module 3: Batch Media Generation at Scale"
    summary: "Run the same generation for every record over parallel Jobs, survive interrupted Spot runs, lower the cost of usable outputs, and stop a run that breaks a spending or quality limit."
    units:
      - content_id: 7f320048-5ebb-4efd-b09b-42f1fbc43139
        title: "Batch Generation with Serverless Jobs"
        path: 01-batch-jobs.md
      - content_id: 03e61ded-aeee-430a-9999-fe5a78d3d50b
        title: "Spot GPUs and Surviving Interruptions"
        path: 02-spot-and-interruption.md
      - content_id: de2bb4fc-720d-4480-b04f-0ef4b65a34d4
        title: "Reducing Media Generation Costs"
        path: 03-optimizing-cost.md
      - content_id: 3aca9b7b-6748-4d37-80f0-c8621730da4c
        title: "Keeping Batch Runs Within Limits"
        path: 04-run-limits.md
    lesson_runs.py:3:import re
    lesson_runs.py:4:from pathlib import Path
    lesson_runs.py:5:from uuid import uuid4
    lesson_runs.py:10:def check_name(name: str) -> None:
    lesson_runs.py:15:def live_id(lesson: str, name: str) -> str:
    lesson_runs.py:43:def remember_run(lesson: str, name: str, folder: Path) -> None:
    lesson_runs.py:57:def previous_report(lesson: str, name: str) -> Path:
    batch_jobs.py:3:import csv
    batch_jobs.py:4:import io
    batch_jobs.py:5:import json
    batch_jobs.py:6:import os
    batch_jobs.py:7:import re
    batch_jobs.py:8:import shlex
    batch_jobs.py:9:import subprocess
    batch_jobs.py:10:import time
    batch_jobs.py:11:from datetime import datetime
    batch_jobs.py:12:from math import ceil
    batch_jobs.py:13:from pathlib import Path
    batch_jobs.py:14:from typing import Any, Literal
    batch_jobs.py:16:import boto3
    batch_jobs.py:17:from botocore.exceptions import ClientError
    batch_jobs.py:18:from PIL import Image, ImageDraw
    batch_jobs.py:19:from pydantic import BaseModel
    batch_jobs.py:35:class PictureResult(BaseModel):
    batch_jobs.py:46:class BatchSummary(BaseModel):
    batch_jobs.py:59:def cli(*args: str) -> str:
    batch_jobs.py:67:def read_rows(path: Path) -> list[Order]:
    batch_jobs.py:73:def write_shard(path: Path, rows: list[Order]) -> None:
    batch_jobs.py:81:class SpotBatch:
    batch_jobs.py:216:def submit_once(request: list[str], receipt: Path) -> str:
    batch_jobs.py:249:def wait_for_jobs(jobs: dict[str, str], interval: int = 15) -> dict[str, str]:
    batch_jobs.py:268:def read_object(s3: Any, bucket: str, key: str) -> bytes | None:
    batch_jobs.py:280:def read_image(s3: Any, bucket: str, key: str) -> Image.Image | None:
    batch_jobs.py:291:def collect_batch(
    batch_jobs.py:342:def contact_sheet(records: list[dict[str, Any]], images: dict[str, Image.Image]) -> Image.Image:
    module2.py:3:import json
    module2.py:4:import os
    module2.py:5:import sys
    module2.py:6:from pathlib import Path
    module2.py:7:from typing import Literal
    module2.py:9:from dotenv import dotenv_values
    module2.py:10:from pydantic import BaseModel, model_validator
    module2.py:11:from pydantic_ai import Agent, BinaryContent, PromptedOutput, RunUsage, UnexpectedModelBehavior
    module2.py:15:from agent_utils import token_factory_model  # noqa: E402
    module2.py:26:class Review(BaseModel):
    module2.py:40:class LLMPrice(BaseModel):
    module2.py:48:def judge_model():
    module2.py:57:async def check_judge_account() -> None:
    module2.py:69:def live_judge() -> Agent:
    module2.py:83:def receipts(path: Path) -> list[dict]:
    module2.py:87:async def review_once(judge: Agent, brief: str, data: bytes, path: Path) -> dict:
    spot_resume.py:3:import hashlib
    spot_resume.py:4:import io
    spot_resume.py:5:import json
    spot_resume.py:6:import time
    spot_resume.py:7:from collections.abc import Iterator
    spot_resume.py:8:from datetime import datetime
    spot_resume.py:9:from pathlib import Path
    spot_resume.py:10:from typing import Any
    spot_resume.py:12:from PIL import Image
    spot_resume.py:13:from pydantic import BaseModel
    spot_resume.py:15:from batch_jobs import PNG_END, TERMINAL, Order, SpotBatch, cli, read_object, wait_for_jobs
    spot_resume.py:21:class ResumeCost(BaseModel):
    spot_resume.py:33:class ResumeSummary(BaseModel):
    spot_resume.py:47:def submit_pausing_worker(
    spot_resume.py:70:def job_info(job_id: str) -> dict[str, Any]:
    spot_resume.py:75:def picture_keys(batch: SpotBatch, attempt: str) -> Iterator[str]:
    spot_resume.py:86:def wait_for_pictures(batch: SpotBatch, job_id: str, label: str, count_needed: int) -> None:
    spot_resume.py:108:def cancel_and_wait(job_id: str, label: str) -> str:
    spot_resume.py:121:def fingerprints(batch: SpotBatch, attempt: str) -> Fingerprints:
    spot_resume.py:150:def save_json(batch: SpotBatch, filename: str, value: dict[str, Any]) -> None:
    spot_resume.py:162:def first_snapshot(batch: SpotBatch, label: str = "first") -> Fingerprints:
    spot_resume.py:174:def drawn_order_ids(batch: SpotBatch, label: str) -> set[str]:
    spot_resume.py:182:def finished_time(
    spot_resume.py:207:def save_summary(
    limited_worker.py:3:import json
    limited_worker.py:4:import signal
    limited_worker.py:5:import sys
    limited_worker.py:6:import time
    limited_worker.py:7:from pathlib import Path
    limited_worker.py:9:from batch_inference import draw_illustration, load_image_model, load_kids, write_text
    limited_worker.py:12:def checkpoint_decision(output: Path, index: int) -> str:
    limited_worker.py:24:def run(csv_path: Path, output: Path) -> None:
    limits_models.py:3:from pydantic import BaseModel
    limits_models.py:5:from batch_costs import PictureReview
    limits_models.py:6:from batch_jobs import Order
    limits_models.py:7:from module2 import LLMPrice
    limits_models.py:12:class Limits(BaseModel):
    limits_models.py:21:class RunConfig(BaseModel):
    limits_models.py:31:class LimitsSummary(BaseModel):
    batch_costs.py:3:from __future__ import annotations
    batch_costs.py:5:import hashlib
    batch_costs.py:6:import io
    batch_costs.py:7:import json
    batch_costs.py:8:from collections import Counter
    batch_costs.py:9:from datetime import UTC, datetime
    batch_costs.py:10:from pathlib import Path
    batch_costs.py:11:from typing import TYPE_CHECKING, Any, Literal, NotRequired, TypedDict
    batch_costs.py:13:from PIL import Image
    batch_costs.py:14:from pydantic import BaseModel
    batch_costs.py:15:from pydantic_ai import Agent
    batch_costs.py:17:from batch_jobs import (
    batch_costs.py:26:from module2 import (
    batch_costs.py:35:from spot_resume import job_info, save_json
    batch_costs.py:44:class PictureReview(BaseModel):
    batch_costs.py:59:class JobTiming(TypedDict):
    batch_costs.py:70:class ScoredJob(JobTiming):
    batch_costs.py:79:class SetupSummary(BaseModel):
    batch_costs.py:100:def split_kids(kids: list[Order], size: int) -> list[list[Order]]:
    batch_costs.py:105:def picture_brief(kid: Order) -> str:
    batch_costs.py:113:def write_json(path: Path, data: object) -> None:
    batch_costs.py:121:def run_jobs(
    batch_costs.py:154:def retry_one_missing(
    batch_costs.py:171:def validate_png(data: bytes) -> None:
    batch_costs.py:180:async def review_picture(
    batch_costs.py:225:def terminal_timing(timing: JobTiming) -> JobTiming:
    batch_costs.py:243:async def score_setup(
    batch_costs.py:283:def summarize(runs: list[ScoredJob], spot_rate: float, token_price: LLMPrice) -> SetupSummary:
    batch_costs.py:324:def save_comparison(
    batch_costs.py:347:def show_examples(
    batch_costs.py:375:async def record_comparison(
    batch_costs.py:402:def deadline_table(report: dict[str, Any], deadline_minutes: float) -> Markdown:
    batch_costs.py:429:def comparison_table(report: dict[str, Any]) -> Markdown:
    pause_worker.py:3:import signal
    pause_worker.py:4:import sys
    pause_worker.py:5:from pathlib import Path
    pause_worker.py:7:from batch_inference import draw_illustration, load_image_model, load_kids, write_text
    pause_worker.py:10:def run(csv_path: Path, output: Path, pause_after: int, order_count: int) -> None:
    run_limits.py:3:import asyncio
    run_limits.py:4:import json
    run_limits.py:5:import math
    run_limits.py:6:import time
    run_limits.py:7:import traceback
    run_limits.py:8:from datetime import UTC, datetime
    run_limits.py:9:from pathlib import Path
    run_limits.py:10:from typing import Any
    run_limits.py:12:from botocore.exceptions import ClientError
    run_limits.py:13:from pydantic_ai import Agent
    run_limits.py:15:from batch_costs import (
    run_limits.py:23:from batch_jobs import TERMINAL, Order, SpotBatch, read_object
    run_limits.py:24:from limits_models import (
    run_limits.py:30:from module2 import TRACES, LLMPrice, receipts
    run_limits.py:31:from spot_resume import cancel_and_wait, finished_time, job_info, save_json
    run_limits.py:37:def validate_order(order: Order) -> None:
    run_limits.py:43:def check_inputs(
    run_limits.py:66:def stored(batch: SpotBatch, filename: str) -> bytes | None:
    run_limits.py:71:def matching_config(
    run_limits.py:86:def finished_run(
    run_limits.py:112:def check_budget(order_count: int, limits: Limits) -> None:
    run_limits.py:119:def reserve_run(
    run_limits.py:152:def judge_spend(job_id: str, price: LLMPrice) -> float:
    run_limits.py:158:def estimated_spend(start: datetime, job_id: str, limits: Limits, price: LLMPrice) -> float:
    run_limits.py:164:def decide(config: RunConfig, spent: float, reviews: list[dict[str, Any]], last_group: bool) -> str:
    run_limits.py:176:async def review_checkpoint(
    run_limits.py:198:async def monitor_job(
    run_limits.py:238:def saved_reviews(batch: SpotBatch, job_id: str, orders: list[Order]) -> list[PictureReview]:
    run_limits.py:251:def saved_cards(batch: SpotBatch) -> set[str]:
    run_limits.py:258:def build_summary(
    run_limits.py:327:async def run_with_limits(
    ✓ • 0ms

## Activity

    $ cat cohorts/2026/homework/03-*/homework.md; cd 03-*/code; sed -n '21,341p' batch_jobs.py; sed -n '86,250p' spot_resume.py
    ## Homework 3: Factory Scale Challenge
    
    > [!NOTE]
    > You need a Nebius project with credits, an Object Storage bucket, and a Token Factory key for the picture judge. Check your account and Spot quota before submitting Jobs. [Module 3 setup](../../../../03-batch-media-generation-at-scale/README.md#run-from-your-own-nebius-account)
    
    Generate **one illustration per order for 200 orders**. Use the Spot quota you already have. One available GPU is enough. Partway through a Job, stop the worker. Can a replacement finish the batch without drawing the same picture twice?
    
    ### Prepare the orders
    
    1. Choose an idea you can personalize, such as a storybook scene or holiday illustration for each child. You can reuse your Homework 1 idea.
    2. Start with the [200-order CSV](../../../../examples/mediafactory/data/kids.csv). Keep each row’s ID and fill in the worker’s required text fields: `wish`, `greeting`, and `prompt`. Check the rows with `load_kids`. Use the same steps as lesson 3.1: `--step text --step illustration`. The text step saves the greeting and prompt in `card.json`; Sana reads the prompt and draws `illustration.png`. [Lesson 3.1](../../../../03-batch-media-generation-at-scale/01-batch-jobs.md)
    3. Before launch, choose a budget, deadline and minimum judge pass rate for the illustrations. If a limit stops the run, report how far you got. [Run limits](../../../../03-batch-media-generation-at-scale/04-run-limits.md)
    
    ### Run, interrupt and resume
    
    1. **Split the orders.** Eight groups of 25 is one option. With one available Spot GPU, run one group at a time. With two, you can run two at once. Apply the same limit to the replacement Job. Use a timeout and `--preemptible --follows-spot-price` on each Job. [Check available quota](../../../../03-batch-media-generation-at-scale/01-batch-jobs.md#quotas-set-how-many-jobs-run-at-once)
    2. **Interrupt one group.** After a few pictures reach the bucket, cancel that Job and wait for it to stop. Save the IDs of the orders in that group with a complete, readable PNG. For example, if the first five pictures in a group of 25 are complete, give the replacement Job only the other 20 IDs.
    3. **Prove what happened.** Read the order IDs the replacement worker actually drew from its illustration timings. Compare them with your saved list. Count every ID on both lists as a redraw. Like lesson 3.2, check that the original pictures still have the same file fingerprints after recovery. [Interrupt and resume](../../../../03-batch-media-generation-at-scale/02-spot-and-interruption.md)
    4. **Read the results.** Use [`review_picture` in `batch_costs.py`](../../../../03-batch-media-generation-at-scale/code/batch_costs.py) to review one saved picture. Count saved pictures and judge passes separately. Measure elapsed time from the first submission through the final outcome, including waits. Add GPU costs for every illustration attempt, including the interrupted Job and its replacement, plus the picture review fees. [Cost example](../../../../03-batch-media-generation-at-scale/03-optimizing-cost.md)
    
    ### Judge a picture against your own brief
    
    Suppose your storybook prompt asks for a child using their gift. A visible child is part of the order. Pass your checklist as `brief` to replace the Christmas checklist used in the lessons.
    
    In your batch notebook, use the `batch` from submission, the `group_name` you passed to `batch.submit`, the returned `job_id`, and the matching CSV row as `order`. Create the judge once and reuse it across orders.
    
    ```python
    from batch_costs import review_picture
    from module2 import live_judge
    
    judge = live_judge()
    brief = (
        f"Storybook scene: {order['prompt']}\n"
        f"Must show: a child using this gift: {order['wishlist']}.\n"
        "Must not show: lettering or logos."
    )
    review = await review_picture(batch, group_name, job_id, order, judge, brief=brief)
    print(order["id"], review["verdict"])
    ```
    
    ### Summary.json template
    
    Keep one `summary.json` for the whole run. Replace the placeholders with your results. For `completed_records`, count distinct orders with a complete PNG. For `accepted_illustrations`, count those that passed the judge. Record order IDs in the two interruption lists. If a limit stopped the run, put the reason in `outcome`.
    
    ```json
    {
      "records": 200,
      "completed_records": null,
      "outcome": "",
      "job_ids": [],
      "peak_parallel_jobs": null,
      "actual_wall_min": null,
      "total_cost_usd": null,
      "accepted_illustrations": null,
      "reviewed_illustrations": null,
      "completed_before_interruption": [],
      "generated_on_resume": [],
      "regenerated_count": null
    }
    ```
    
    ### Question 1
    
    How many minutes elapsed from the first Job submission to the end of your run?
    
    ### Question 2
    
    What was the highest number of Spot Jobs running at the same time? Enter 1 if you ran them one at a time.
    
    ### Question 3
    
    What was the estimated cost of the illustration run, including recovery and reviews, in USD?
    
    ### Question 4
    
    How many previously saved pictures did the replacement Job draw again? Enter 0 if it skipped them all.
    
    ### Optional: add voice or video
    
    After saving your illustration summary, you can try either extension on as many or as few orders as you like. Use `--step greeting` to turn a saved greeting into speech, or `--step clip` to animate a saved illustration. Point the worker at the order’s original output folder. The four homework answers cover the illustration run only. [Module 1 worker and disk settings](../../../../01-consistent-media-generation-on-serverless-gpus/04-serving-vs-batch.md)
    
    ## Learning in Public
    
    Share your run in a short post. Tag DataTalksClub and Nebius, and submit the post link with your homework. Don't share credentials, Endpoint tokens or bucket keys.
    
    See the [learning in public guide](https://datatalks.club/docs/courses/zoomcamp-logistics/learning-in-public/) for more ideas.
    
    ### Example post for LinkedIn
    
    ```text
    Completed Module 3 of Production AI Agents for Generative Media!
    
    I generated <N> personalized illustrations on Nebius Serverless AI, with <peak Jobs> Spot Jobs running at once.
    The run took <minutes> minutes and cost about $<total>, including recovery.
    I interrupted one Job. Its replacement drew <N> missing pictures and redrew <Z> previously saved pictures.
    
    My code: <LINK>
    
    @DataTalksClub @Nebius
    ```
    
    ## Submit the results
    
    * Submit your results and your `summary.json` here: https://datatalks.club/courses/production-ai-agents-generative-media/2026/homework/module3
    * All questions are about your own run. Any honest answer counts.
    
    ## Clean up
    
    Cancel any Jobs still running after a stop or failure. Stop any Endpoints you used and delete any DevLabs you created for this homework once you have saved your work. Keep the evidence for your submission, remove temporary storage you no longer need, and check **Billing → Usage** the next day.
    TERMINAL = {"COMPLETED", "CANCELLED", "CANCELED", "FAILED", "ERROR", "DELETING"}
    
    WORKER_IMAGE = "docker.io/mnrozhkov/santa-worker:v0.1.0"
    PLATFORM = "gpu-h100-sxm"
    PRESET = "1gpu-16vcpu-200gb"
    DISK_SIZE = "100Gi"
    JOB_TIMEOUT = "1h"
    JOB_WAIT_SECONDS = 75 * 60
    PNG_END = bytes.fromhex("00000000 49454e44 ae426082")
    IMAGE_SIZE = (512, 512)
    
    type Order = dict[str, str]
    
    
    class PictureResult(BaseModel):
        """The outcome of one child's illustration."""
    
        id: str
        name: str
        job_id: str
        status: Literal["completed", "failed"]
        image: str | None
        reason: str | None = None
    
    
    class BatchSummary(BaseModel):
        """Job states and per-order results for lesson 3.1."""
    
        run_id: str
        jobs: dict[str, str]
        job_states: dict[str, str]
        worker_windows: dict[str, dict[str, str]]
        worker_overlap_s: float | None
        completed: int
        failed: int
        records: list[PictureResult]
    
    
    def cli(*args: str) -> str:
        """Run a Nebius CLI command and return its output."""
        result = subprocess.run(["nebius", *args], capture_output=True, text=True)
        if result.returncode:
            raise RuntimeError(result.stderr.strip() or result.stdout.strip())
        return result.stdout.strip()
    
    
    def read_rows(path: Path) -> list[Order]:
        """Read the CSV in its original order."""
        with path.open(newline="", encoding="utf-8") as stream:
            return list(csv.DictReader(stream))
    
    
    def write_shard(path: Path, rows: list[Order]) -> None:
        """Write the orders assigned to one Job."""
        with path.open("w", newline="", encoding="utf-8") as stream:
            writer = csv.DictWriter(stream, fieldnames=list(rows[0]))
            writer.writeheader()
            writer.writerows(rows)
    
    
    class SpotBatch:
        """Submit the course worker and read its outputs from one run folder."""
    
        def __init__(self, bucket: str, worker: str = WORKER_IMAGE, *, run_id: str) -> None:
            """Read the CLI project, verify bucket access over S3 and create the local run folder."""
            self.profile = cli("profile", "current")
            self.project = cli("config", "get", "parent-id")
            self.subnet = os.getenv("NEBIUS_SUBNET_ID")
            # fmt: off
            info = json.loads(cli(
                "storage", "bucket", "get-by-name",
                "--name", bucket,
                "--parent-id", self.project,
                "--format", "json",
            ))
            # fmt: on
            self.region = info["status"]["region"]
            self.bucket_id = info["metadata"]["id"]
            self.bucket = bucket
            self.worker = worker
            self.storage_session = boto3.Session()
            self.s3 = self.storage_session.client(
                "s3",
                region_name=self.region,
                endpoint_url=f"https://storage.{self.region}.nebius.cloud",
            )
            self.s3.head_bucket(Bucket=bucket)
    
            # Reopening a notebook should reuse its Job receipts.
            home = Path(__file__).parent / "runs" / self.project / bucket
            home.mkdir(parents=True, exist_ok=True)
            self.run_id = run_id
            if not re.fullmatch(r"[a-z][a-z0-9-]{0,35}[a-z0-9]", self.run_id):
                raise ValueError("Use 2–37 lowercase letters, digits or hyphens for the run name.")
            self.folder = home / self.run_id
            self.folder.mkdir(exist_ok=True)
            self.prefix = f"runs/03-batch-media-generation-at-scale/{self.run_id}"
    
        def check_summary(self, lesson: str) -> None:
            """Reject a run name whose saved summary belongs to another lesson."""
            identifiers = {
                "3.1": {"records", "worker_windows"},
                "3.2": {"drawn_on_resume", "regenerated_count"},
                "3.3": {"runs", "judge_usd_per_million"},
                "3.4": {"limits", "stop_reason"},
            }
            raw = read_object(self.s3, self.bucket, f"{self.prefix}/summary.json")
            if raw is not None:
                report = json.loads(raw)
                if not isinstance(report, dict) or not identifiers[lesson].issubset(report):
                    raise ValueError(
                        f"This summary is not from lesson {lesson}. Please use a new run name."
                    )
    
        def show_account(self) -> None:
            """Show the routing information used by this kernel. No Job is submitted."""
            print("Nebius CLI profile:", self.profile)
            print("Jobs project:", self.project)
            print("Bucket access verified:", self.bucket, f"({self.region})")
            print("Storage profile:", self.storage_session.profile_name)
            print("Storage credential source:", self.storage_session.get_credentials().method)
            print("Subnet:", self.subnet or "project default")
    
        def submit(
            self,
            label: str,
            children: list[Order],
            *,
            worker_command: str | None = None,
            extra_files: tuple[tuple[Path, str], ...] = (),
        ) -> str:
            """Submit a CSV to the Module 1 worker or the supplied lesson script."""
            shard = self.folder / f"{label}.csv"
            if shard.exists() and read_rows(shard) != children:
                raise ValueError(
                    f"{label} already has a different list of children. Use a new run name."
                )
            write_shard(shard, children)
            worker_args = worker_command or (
                f"/app/batch_inference.py --kids /inputs/kids.csv --n {len(children)} "
                f"--step text --step illustration --out /data/{self.prefix}/{label} "
                f"--region {self.region} --platform {PLATFORM} --preset {PRESET} --billing preemptible"
            )
            # fmt: off
            request = [
                "ai", "job", "create",
                "--parent-id", self.project,
                "--name", f"{self.run_id}-{label}",
                "--image", self.worker,
                "--container-command", "python",
                "--args", worker_args,
                "--platform", PLATFORM,
                "--preset", PRESET,
                "--preemptible",
                "--follows-spot-price",
                "--disk-size", DISK_SIZE,
                "--timeout", JOB_TIMEOUT,
                "--restart-policy", "never",
                "--inject-file", f"{shard}:/inputs/kids.csv",
                "--volume", f"{self.bucket_id}:/data:rw",
            ]
            # fmt: on
            for local, remote in extra_files:
                request.extend(["--inject-file", f"{local}:{remote}"])
            if self.subnet:
                request.extend(["--subnet-id", self.subnet])
            receipt = self.folder / f"{label}-job.json"
            if not receipt.exists():
                cli(*request, "--dry-run")
            return submit_once(request, receipt)
    
        def image(self, label: str, child_id: str) -> Image.Image:
            """Load one child’s finished illustration from the bucket."""
            key = f"{self.prefix}/{label}/cards/{child_id}/illustration.png"
            image = read_image(self.s3, self.bucket, key)
            if image is None:
                raise FileNotFoundError(f"s3://{self.bucket}/{key}")
            return image
    
        def results(
            self, groups: dict[str, list[Order]], jobs: dict[str, str], states: dict[str, str]
        ) -> tuple[dict[str, Any], dict[str, Image.Image]]:
            """Save the batch summary locally and in the bucket and return its pictures."""
            summary, images = collect_batch(self.s3, self.bucket, self.prefix, groups, jobs, states)
            report = json.dumps(summary, indent=2)
            (self.folder / "summary.json").write_text(report)
            self.s3.put_object(
                Bucket=self.bucket,
                Key=f"{self.prefix}/summary.json",
                Body=report.encode(),
                ContentType="application/json",
            )
            return summary, images
    
    
    def submit_once(request: list[str], receipt: Path) -> str:
        """A second execution of a cell reuses its Job, including after a kernel restart."""
        name = request[request.index("--name") + 1]
        try:
            with receipt.open("x") as stream:
                stream.write(json.dumps({"name": name}))
        except FileExistsError:
            saved = json.loads(receipt.read_text())
            if "job_id" in saved:
                return saved["job_id"]
            # A prior submission might have reached Nebius before its ID was saved.
            # If lookup fails, leave the receipt in place for manual reconciliation.
            project = request[request.index("--parent-id") + 1]
            # fmt: off
            job = json.loads(cli(
                "ai", "job", "get-by-name",
                "--name", name,
                "--parent-id", project,
                "--format", "json",
            ))
            # fmt: on
            job_id = job["metadata"]["id"]
        else:
            command = [*request, "--async", "--format", "json"]
            print(shlex.join(["nebius", *command]), flush=True)
            operation = json.loads(cli(*command))
            job_id = operation["resource_id"]
        temporary = receipt.with_suffix(".tmp")
        temporary.write_text(json.dumps({"name": name, "job_id": job_id}))
        temporary.replace(receipt)
        return job_id
    
    
    def wait_for_jobs(jobs: dict[str, str], interval: int = 15) -> dict[str, str]:
        """Poll until each Job reaches a terminal state."""
        states = {}
        deadline = time.monotonic() + JOB_WAIT_SECONDS
        while time.monotonic() < deadline:
            for label, job_id in jobs.items():
                if states.get(label) in TERMINAL:
                    continue
                job = json.loads(cli("ai", "job", "get", job_id, "--format", "json"))
                state = job["status"]["state"]
                if states.get(label) != state:
                    print(f"{label}  {job_id}  {state}", flush=True)
                states[label] = state
            if all(state in TERMINAL for state in states.values()):
                return states
            time.sleep(interval)
        raise TimeoutError(f"Check these Jobs in the console before submitting again: {jobs}")
    
    
    def read_object(s3: Any, bucket: str, key: str) -> bytes | None:
        """Read a bucket object, returning None for a missing key."""
        try:
            response = s3.get_object(Bucket=bucket, Key=key)
        except ClientError as exc:
            if exc.response["Error"]["Code"] in {"NoSuchKey", "404", "NotFound"}:
                return None
            raise
        with response["Body"] as stream:
            return stream.read()
    
    
    def read_image(s3: Any, bucket: str, key: str) -> Image.Image | None:
        """Decode a stored PNG as an RGB picture."""
        data = read_object(s3, bucket, key)
        if data is None:
            return None
        with Image.open(io.BytesIO(data)) as image:
            if image.format != "PNG":
                raise ValueError(f"Expected a PNG at {key}")
            return image.convert("RGB")
    
    
    def collect_batch(
        s3: Any,
        bucket: str,
        prefix: str,
        groups: dict[str, list[Order]],
        jobs: dict[str, str],
        states: dict[str, str],
    ) -> tuple[dict[str, Any], dict[str, Image.Image]]:
        """Check each PNG, including outputs from workers that stopped partway through."""
        images = {}
        records = []
        windows = {}
        for label, group in groups.items():
            for row in group:
                child_id = row["id"]
                key = f"{prefix}/{label}/cards/{child_id}/illustration.png"
                record = {"id": child_id, "name": row["name"], "job_id": jobs[label]}
                try:
                    image = read_image(s3, bucket, key)
                except (ValueError, OSError) as exc:
                    record.update(status="failed", image=None, reason=f"invalid PNG: {exc}")
                else:
                    if image is None:
                        record.update(status="failed", image=None, reason="missing PNG")
                    else:
                        images[child_id] = image
                        record.update(status="completed", image=f"s3://{bucket}/{key}")
                records.append(record)
            raw = read_object(s3, bucket, f"{prefix}/{label}/metrics_batch.json")
            if raw is not None:
                timing = json.loads(raw)
                windows[label] = {k: timing[k] for k in ("started_at", "finished_at")}
    
        overlap = None
        if len(windows) == 2:
            start = max(datetime.fromisoformat(w["started_at"]) for w in windows.values())
            end = min(datetime.fromisoformat(w["finished_at"]) for w in windows.values())
            overlap = round(max(0.0, (end - start).total_seconds()), 3)
        summary = BatchSummary(
            run_id=prefix.rsplit("/", 1)[-1],
            jobs=jobs,
            job_states=states,
            worker_windows=windows,
            worker_overlap_s=overlap,
            completed=len(images),
            failed=len(records) - len(images),
            records=records,
        )
        return summary.model_dump(exclude_unset=True), images
    
    
    def wait_for_pictures(batch: SpotBatch, job_id: str, label: str, count_needed: int) -> None:
        """Wait for a checkpoint or an earlier Spot interruption."""
        previous = None
        deadline = time.monotonic() + PICTURE_WAIT_SECONDS
        while time.monotonic() < deadline:
            count = sum(1 for _ in picture_keys(batch, label))
            state = job_info(job_id)["status"]["state"]
            if (state, count) != previous:
                print(f"{state} · {count} pictures in the bucket", flush=True)
                previous = (state, count)
            if state in TERMINAL:
                if fingerprints(batch, label):
                    return  # A real Spot interruption may arrive before the checkpoint.
                raise RuntimeError(
                    f"{job_id} stopped before saving a picture. Use a new run name for the demo."
                )
            if count >= count_needed:
                return
            time.sleep(5)
        raise TimeoutError(f"Check {job_id} in the Jobs console.")
    
    
    def cancel_and_wait(job_id: str, label: str) -> str:
        """Cancel a running Job and wait for the terminal state."""
        state = job_info(job_id)["status"]["state"]
        if state not in TERMINAL and state not in {"CANCELLING", "CANCELING"}:
            print(f"nebius ai job cancel {job_id} --async", flush=True)
            try:
                cli("ai", "job", "cancel", job_id, "--async")
            except RuntimeError:
                if job_info(job_id)["status"]["state"] not in TERMINAL:
                    raise
        return wait_for_jobs({label: job_id}, interval=3)[label]
    
    
    def fingerprints(batch: SpotBatch, attempt: str) -> Fingerprints:
        """Fingerprint complete PNGs so resumed work can be checked independently."""
        pictures = {}
        for key in picture_keys(batch, attempt):
            obj = batch.s3.get_object(Bucket=batch.bucket, Key=key)
            with obj["Body"] as stream:
                data = stream.read()
            try:
                with Image.open(io.BytesIO(data)) as picture:
                    if picture.format != "PNG":
                        raise ValueError("expected a PNG")
                    picture.verify()
                # Pillow can decode all pixels even if the upload lost its final checksum.
                if not data.endswith(PNG_END):
                    raise ValueError("missing complete PNG end marker")
                with Image.open(io.BytesIO(data)) as picture:
                    picture.load()
            except (OSError, ValueError, SyntaxError) as error:
                print(f"Skipping incomplete picture {key}: {error}")
                continue
            child_id = key.split("/")[-2]
            pictures[child_id] = {
                "key": key,
                "sha256": hashlib.sha256(data).hexdigest(),
                "last_modified": obj["LastModified"].isoformat(),
            }
        return pictures
    
    
    def save_json(batch: SpotBatch, filename: str, value: dict[str, Any]) -> None:
        """Save a JSON report in the bucket and the matching local folder."""
        data = json.dumps(value, indent=2, sort_keys=True)
        batch.s3.put_object(
            Bucket=batch.bucket,
            Key=f"{batch.prefix}/{filename}",
            Body=data.encode(),
            ContentType="application/json",
        )
        (batch.folder / filename).write_text(data)
    
    
    def first_snapshot(batch: SpotBatch, label: str = "first") -> Fingerprints:
        """Reuse the original fingerprint snapshot across notebook restarts."""
        saved = read_object(batch.s3, batch.bucket, f"{batch.prefix}/before-resume.json")
        if saved is not None:
            return json.loads(saved)
        before = fingerprints(batch, label)
        if not before:
            raise RuntimeError("No complete PNGs found to resume from.")
        save_json(batch, "before-resume.json", before)
        return before
    
    
    def drawn_order_ids(batch: SpotBatch, label: str) -> set[str]:
        """Read the IDs that the worker actually drew from its illustration timings."""
        data = read_object(batch.s3, batch.bucket, f"{batch.prefix}/{label}/metrics_batch.json")
        if data is None:
            raise RuntimeError(f"The {label} Job has no final metrics. Check its status and logs.")
        return set(json.loads(data)["steps"]["illustration"]["latency_s"])
    
    
    def finished_time(
        batch: SpotBatch, label: str, job: dict[str, Any], *, fallback_key: str | None = None
    ) -> datetime:
        """Read the Job end time or use a supplied post-stop object as an upper estimate."""
        status = job["status"]
        if status.get("finished_at"):
            return datetime.fromisoformat(status["finished_at"])
        if status["state"] in {"CANCELLED", "CANCELED"}:
            # fmt: off
            ops = json.loads(cli(
                "ai", "job", "operation", "list",
                "--resource-id", job["metadata"]["id"],
                "--format", "json",
            ))
            # fmt: on
            for op in ops.get("operations", []):
                if op["description"].lower() == "cancel job" and op.get("finished_at"):
                    return datetime.fromisoformat(op["finished_at"])
        # Some Spot failures have no end time. The saved snapshot was taken just after the stop.
        if fallback_key is not None:
            obj = batch.s3.head_object(Bucket=batch.bucket, Key=f"{batch.prefix}/{fallback_key}")
            return obj["LastModified"]
        raise ValueError(f"No finish time is available for Job {label}.")
    
    
    def save_summary(
        batch: SpotBatch,
        jobs: dict[str, str],
        before: Fingerprints,
        drawn: set[str],
        spot_rate: float,
        regular_rate: float,
        *,
        interrupted_label: str = "first",
    ) -> dict[str, Any]:
        """Save the evidence for this run alongside the pictures."""
        seconds = 0.0
        states = {}
        for label, job_id in jobs.items():
            job = job_info(job_id)
            states[label] = job["status"]["state"]
            created = datetime.fromisoformat(job["metadata"]["created_at"])
            fallback = "before-resume.json" if label == interrupted_label else None
            finished = finished_time(batch, label, job, fallback_key=fallback)
            seconds += (finished - created).total_seconds()
        hours = seconds / 3600
        cost = ResumeCost(
            basis="one GPU per Job, create-to-finish elapsed time, fixed example rates",
            gpu_hours_estimate=round(hours, 4),
            spot_usd_per_hour=spot_rate,
            on_demand_usd_per_hour=regular_rate,
            spot_usd_estimate=round(hours * spot_rate, 4),
            on_demand_usd_estimate=round(hours * regular_rate, 4),
            saved_usd_estimate=round(hours * (regular_rate - spot_rate), 4),
        )
        redrawn = drawn.intersection(before)
        report = ResumeSummary(
            run_id=batch.run_id,
            jobs=jobs,
            job_states=states,
            completed_before_interruption=sorted(before),
            drawn_on_resume=sorted(drawn),
            regenerated_ids=sorted(redrawn),
            regenerated_count=len(redrawn),
            completed=len(drawn.union(before)),
            cost=cost,
        ).model_dump()
        save_json(batch, "summary.json", report)
        return report
    ✓ • 0ms

## Activity

    $ cd 03-*/code; sed -n '121,324p' batch_costs.py; cat module2.py; sed -n '112,237p;327,$p' run_limits.py; cat limited_worker.py pause_worker.py; cd ../../02-*/code; rg -n '^class |^def |^async def |1024|1600M|float16|guidance|steps|mps|thread' local_serverless.py local_agent_utils.py sana-server.py wan-server.py; /Volumes/Patriot/Users/peter/Downloads/anaconda3/envs/ai-studio/bin/python -V
    def run_jobs(
        batch: SpotBatch, groups: list[list[Order]], label: str, parallel: int
    ) -> dict[str, JobTiming]:
        """Submit each group once. Use the same concurrency limit for every group size."""
        if parallel < 1:
            raise ValueError("Use at least one parallel Job.")
        jobs = {}
        for start in range(0, len(groups), parallel):
            wave = {}
            for index, children in enumerate(groups[start : start + parallel], start=start + 1):
                name = f"{label}-{index:02d}"
                wave[name] = batch.submit(name, children)
            states = wait_for_jobs(wave)
            for name, job_id in wave.items():
                job = job_info(job_id)
                receipt = batch.folder / f"{name}-timing.json"
                # Some interrupted Jobs have no finish timestamp. Record the first observed
                # terminal state; it bounds this Job's elapsed time on the high side.
                if not receipt.exists():
                    write_json(
                        receipt,
                        {
                            "id": job_id,
                            "state": states[name],
                            "created": job["metadata"]["created_at"],
                            "finished": job["status"].get("finished_at"),
                            "observed": datetime.now(UTC).isoformat(),
                        },
                    )
                jobs[name] = json.loads(receipt.read_text())
        return jobs
    
    
    def retry_one_missing(
        batch: SpotBatch, groups: list[list[Order]], jobs: dict[str, JobTiming], label: str
    ) -> tuple[list[list[Order]], dict[str, JobTiming]]:
        """Retry at most one missing picture in the one-child setup; larger shards get no retry."""
        for index, children in enumerate(groups, 1):
            name = f"{label}-{index:02d}"
            if jobs[name]["state"] == "COMPLETED":
                continue
            kid = children[0]
            try:
                batch.image(name, kid["id"]).close()
            except (OSError, ValueError):
                print(f"Retrying {kid['name']}, whose Job stopped before saving a usable picture.")
                return [children], run_jobs(batch, [children], f"{label}-retry", parallel=1)
        return [], {}
    
    
    def validate_png(data: bytes) -> None:
        """Decode all pixels and verify the worker's expected PNG dimensions and end marker."""
        with Image.open(io.BytesIO(data)) as image:
            if image.format != "PNG" or image.size != IMAGE_SIZE or not data.endswith(PNG_END):
                width, height = IMAGE_SIZE
                raise ValueError(f"expected a {width} × {height} PNG from the Module 1 worker")
            image.load()
    
    
    async def review_picture(
        batch: SpotBatch,
        name: str,
        job_id: str,
        kid: Order,
        judge: Agent,
        *,
        brief: str | None = None,
    ) -> dict[str, Any]:
        """Review a saved PNG against the supplied brief, or the lesson's Christmas brief."""
        if brief is not None and not brief.strip():
            raise ValueError("Give the judge a non-empty brief.")
        child = kid["id"]
        key = f"{batch.prefix}/{name}/cards/{child}/illustration.png"
        review = PictureReview(id=child, name=kid["name"], job_id=job_id, key=key)
        data = read_object(batch.s3, batch.bucket, key)
        if data is None:
            return review.model_dump(exclude_none=True)
        try:
            validate_png(data)
        except (OSError, ValueError) as error:
            review.verdict, review.reasons = "INVALID", [str(error)]
            return review.model_dump(exclude_none=True)
    
        review.image_sha256 = hashlib.sha256(data).hexdigest()
        if brief is None:
            brief = picture_brief(kid)
        identity = hashlib.sha256(
            data + brief.encode() + VISION_MODEL.encode() + INSTRUCTIONS.encode()
        ).hexdigest()
        folder = batch.folder / "reviews" / name / child
        result_file = folder / f"{identity}.json"
        if result_file.exists():
            return {**review.model_dump(exclude_none=True), **json.loads(result_file.read_text())}
    
        folder.mkdir(parents=True, exist_ok=True)
        png = folder / "illustration.png"
        png.write_bytes(data)
        trace = TRACES / job_id / child / f"{identity}.jsonl"
        verdict = await review_once(judge, brief, data, trace)
        result = {**review.model_dump(exclude_none=True), **verdict}
        write_json(result_file, result)
        return result
    
    
    def terminal_timing(timing: JobTiming) -> JobTiming:
        """A failed create operation can timestamp a Spot loss before the worker starts."""
        if timing["finished"] or timing["state"] != "FAILED":
            return timing
        operations = json.loads(
            cli("ai", "job", "operation", "list", "--resource-id", timing["id"], "--format", "json")
        )
        for op in operations.get("operations", []):
            error = op.get("status") or {}
            if (
                op.get("description", "").lower() == "create job"
                and op.get("finished_at")
                and "startup was interrupted" in error.get("message", "").lower()
            ):
                return {**timing, "finished": op["finished_at"], "failed_at_startup": True}
        return timing
    
    
    async def score_setup(
        batch: SpotBatch,
        groups: list[list[Order]],
        label: str,
        jobs: dict[str, JobTiming],
        judge: Agent,
    ) -> list[ScoredJob]:
        """Keep incomplete Jobs in the spend and judge every usable PNG they produced."""
        runs = []
        for index, children in enumerate(groups, start=1):
            name = f"{label}-{index:02d}"
            timing = terminal_timing(jobs[name])
            end = datetime.fromisoformat(timing["finished"] or timing["observed"])
            created = datetime.fromisoformat(timing["created"])
            seconds = (end - created).total_seconds()
            raw = read_object(batch.s3, batch.bucket, f"{batch.prefix}/{name}/metrics_batch.json")
            startup = draw = None
            if raw is not None:
                metrics = json.loads(raw)
                images = metrics["steps"]["illustration"]
                startup = (datetime.fromisoformat(metrics["started_at"]) - created).total_seconds()
                startup += images["load_s"]
                draw = sum(images["latency_s"].values())
            elif timing.get("failed_at_startup"):
                startup, draw = seconds, 0.0
            records = []
            for kid in children:
                records.append(await review_picture(batch, name, timing["id"], kid, judge))
            runs.append(
                {
                    **timing,
                    "elapsed_s": seconds,
                    "startup_and_load_s": startup,
                    "drawing_s": draw,
                    "pictures": records,
                }
            )
        return runs
    
    
    def summarize(runs: list[ScoredJob], spot_rate: float, token_price: LLMPrice) -> SetupSummary:
        """Price every attempt in a setup and divide the total cost by its accepted pictures."""
        pictures = [picture for run in runs for picture in run["pictures"]]
        verdicts = Counter(p["verdict"] for p in pictures)
        accepted = verdicts["PASS"]
        reviewed = sum(p["verdict"] not in {"MISSING", "INVALID"} for p in pictures)
        tokens_in = sum(p["tokens_in"] for p in pictures)
        tokens_out = sum(p["tokens_out"] for p in pictures)
        elapsed = sum(run["elapsed_s"] for run in runs)
        first_submit = min(datetime.fromisoformat(run["created"]) for run in runs)
        last_finish = max(datetime.fromisoformat(run["finished"] or run["observed"]) for run in runs)
        gpu_cost = elapsed * spot_rate / 3600
        judge_cost = token_price.cost(tokens_in, tokens_out)
        total = gpu_cost + judge_cost
    
        def minutes(field: Literal["startup_and_load_s", "drawing_s"]) -> float | None:
            """Total measured minutes, or None if a Job stopped before writing its metrics."""
            if any(run[field] is None for run in runs):
                return None
            return sum(run[field] for run in runs) / 60
    
        return SetupSummary(
            jobs=len(runs),
            requested=len({p["id"] for p in pictures}),
            reviewed=reviewed,
            accepted=accepted,
            verdicts=dict(verdicts),
            pass_rate=accepted / reviewed if reviewed else None,
            gpu_hours=elapsed / 3600,
            wall_min=(last_finish - first_submit).total_seconds() / 60,
            tokens_in=tokens_in,
            tokens_out=tokens_out,
            startup_and_load_min=minutes("startup_and_load_s"),
            drawing_min=minutes("drawing_s"),
            gpu_usd=gpu_cost,
            judge_usd=judge_cost,
            total_usd=total,
            usd_per_accepted=total / accepted if accepted else None,
        )
    
    
    def save_comparison(
    """Use lesson 2.4's image review in a batch, keeping one usage receipt per attempt."""
    
    import json
    import os
    import sys
    from pathlib import Path
    from typing import Literal
    
    from dotenv import dotenv_values
    from pydantic import BaseModel, model_validator
    from pydantic_ai import Agent, BinaryContent, PromptedOutput, RunUsage, UnexpectedModelBehavior
    
    MODULE2_CODE = Path(__file__).resolve().parents[2] / "02-multi-agent-media-workflows" / "code"
    sys.path.insert(0, str(MODULE2_CODE))
    from agent_utils import token_factory_model  # noqa: E402
    
    TRACES = Path(__file__).resolve().parent / "runs" / "judge"
    VISION_MODEL = "google/gemma-3-27b-it"
    INSTRUCTIONS = (
        "Review the illustration against the supplied brief. PASS only if everything "
        "under Must show is clearly visible and nothing under Must not show appears. "
        "Otherwise RETRY, list the problems and suggest a fix for the prompt."
    )
    
    
    class Review(BaseModel):
        """The Review from lesson 2.4, where it is defined in the notebook."""
    
        verdict: Literal["PASS", "RETRY"]
        problems: list[str]
        fix: str
    
        @model_validator(mode="after")
        def retry_says_what_to_change(self):
            if self.verdict == "RETRY" and not (self.problems and self.fix.strip()):
                raise ValueError("A RETRY needs at least one problem and a fix for the prompt.")
            return self
    
    
    class LLMPrice(BaseModel):
        input_per_m: float
        output_per_m: float
    
        def cost(self, tokens_in: int, tokens_out: int) -> float:
            return (tokens_in * self.input_per_m + tokens_out * self.output_per_m) / 1e6
    
    
    def judge_model():
        key = dotenv_values(MODULE2_CODE / ".env").get("NEBIUS_API_KEY")
        if key:
            os.environ["NEBIUS_API_KEY"] = key
        elif not os.getenv("NEBIUS_API_KEY"):
            raise ValueError("Set NEBIUS_API_KEY in Module 2 code/.env or in your environment.")
        return token_factory_model(VISION_MODEL)
    
    
    async def check_judge_account() -> None:
        models = await judge_model().client.models.list()
        if VISION_MODEL not in {model.id for model in models.data}:
            raise ValueError(f"{VISION_MODEL} is unavailable on this account.")
        source = (
            "Module 2 code/.env"
            if dotenv_values(MODULE2_CODE / ".env").get("NEBIUS_API_KEY")
            else "kernel environment"
        )
        print(f"Token Factory model access verified: {VISION_MODEL} (key from {source})")
    
    
    def live_judge() -> Agent:
        # Gemma takes a JSON schema through response_format rather than a tool call.
        response_format = {
            "type": "json_schema",
            "json_schema": {"name": "review", "schema": Review.model_json_schema()},
        }
        return Agent(
            judge_model(),
            output_type=PromptedOutput(Review),
            instructions=INSTRUCTIONS,
            model_settings={"temperature": 0, "extra_body": {"response_format": response_format}},
        )
    
    
    def receipts(path: Path) -> list[dict]:
        return [json.loads(line) for line in path.read_text().splitlines()] if path.exists() else []
    
    
    async def review_once(judge: Agent, brief: str, data: bytes, path: Path) -> dict:
        """Recover a finished verdict and include token use from earlier interrupted attempts."""
        previous = receipts(path)
        if previous and previous[-1]["review"] is not None:
            return previous[-1]["review"]
        usage = RunUsage()
        result = None
        try:
            try:
                run = await judge.run(
                    [brief, BinaryContent(data=data, media_type="image/png")], usage=usage
                )
                result = {
                    "verdict": run.output.verdict,
                    "reasons": run.output.problems,
                    "fix": run.output.fix,
                }
            except UnexpectedModelBehavior as exc:
                result = {"verdict": "UNPARSEABLE", "reasons": [str(exc)]}
            result["tokens_in"] = usage.input_tokens + sum(r["tokens_in"] for r in previous)
            result["tokens_out"] = usage.output_tokens + sum(r["tokens_out"] for r in previous)
            return result
        finally:
            path.parent.mkdir(parents=True, exist_ok=True)
            with path.open("a") as out:
                print(
                    json.dumps(
                        {
                            "tokens_in": usage.input_tokens,
                            "tokens_out": usage.output_tokens,
                            "review": result,
                        }
                    ),
                    file=out,
                )
    def check_budget(order_count: int, limits: Limits) -> None:
        """Reserve enough budget for the entire time limit and a review for every picture."""
        allowance = limits.timeout_minutes / 60 * limits.spot_rate + order_count * REVIEW_RESERVE
        if allowance > limits.budget_usd:
            raise ValueError(f"Job not submitted: estimated allowance ${allowance:.4f} exceeds budget.")
    
    
    def reserve_run(
        batch: SpotBatch, orders: list[Order], limits: Limits, size: int, price: LLMPrice
    ) -> RunConfig:
        """Reuse a local deadline or reserve a fresh manifest before starting a worker."""
        path = batch.folder / "limits.json"
        if path.exists():
            config = matching_config(path.read_bytes(), orders, limits, size, price)
        else:
            config = RunConfig(
                limits=limits,
                orders=orders,
                checkpoint_size=size,
                judge_usd_per_million=price,
                worker_deadline=time.time() + limits.timeout_minutes * 60,
            )
            # Only one notebook can claim the bucket prefix and its ready/decision files.
            try:
                batch.s3.put_object(
                    Bucket=batch.bucket,
                    Key=f"{batch.prefix}/manifest.json",
                    Body=config.model_dump_json().encode(),
                    IfNoneMatch="*",
                )
            except ClientError as error:
                if error.response["ResponseMetadata"]["HTTPStatusCode"] == 412:
                    raise ValueError(
                        "Run already started. Resume in the original folder or use a new run name."
                    ) from error
                raise
        write_json(path, config.model_dump())
        return config
    
    
    def judge_spend(job_id: str, price: LLMPrice) -> float:
        """Price every recorded judge reply, including retries and partial checkpoints."""
        events = [event for path in (TRACES / job_id).glob("*/*.jsonl") for event in receipts(path)]
        return price.cost(sum(e["tokens_in"] for e in events), sum(e["tokens_out"] for e in events))
    
    
    def estimated_spend(start: datetime, job_id: str, limits: Limits, price: LLMPrice) -> float:
        """Combine the elapsed GPU estimate with tokens already used."""
        elapsed = (datetime.now(UTC) - start).total_seconds()
        return elapsed / 3600 * limits.spot_rate + judge_spend(job_id, price)
    
    
    def decide(config: RunConfig, spent: float, reviews: list[dict[str, Any]], last_group: bool) -> str:
        """Compare elapsed time, estimated spend and cumulative acceptance with their limits."""
        if time.time() >= config.worker_deadline:
            return "job_timeout"
        if spent >= config.limits.budget_usd:
            return "budget_limit"
        accepted = sum(r["verdict"] == "PASS" for r in reviews)
        if accepted / len(reviews) < config.limits.min_acceptance:
            return "acceptance_rate_below_minimum"
        return "queue_completed" if last_group else "continue"
    
    
    async def review_checkpoint(
        batch: SpotBatch,
        job_id: str,
        group: list[Order],
        judge: Agent,
        reviews: list[dict[str, Any]],
        floor: float,
    ) -> None:
        """Review one ready group concurrently and persist its verdicts in queue order."""
        async with asyncio.TaskGroup() as tasks:
            pending = [
                tasks.create_task(review_picture(batch, LABEL, job_id, order, judge)) for order in group
            ]
        results = [task.result() for task in pending]
        reviews.extend(results)
        write_json(batch.folder / "reviews.json", reviews)
        for picture in results:
            print(f"  {picture['name']}: {picture['verdict']}", flush=True)
        accepted = sum(r["verdict"] == "PASS" for r in reviews)
        print(f"{accepted}/{len(reviews)} accepted · floor {floor:.0%}", flush=True)
    
    
    async def monitor_job(
        batch: SpotBatch, job_id: str, config: RunConfig, price: LLMPrice, judge: Agent
    ) -> None:
        """Read ready markers, check budget and quality, then release each checkpoint."""
        start = datetime.fromisoformat(job_info(job_id)["metadata"]["created_at"])
        previous_state = None
        reviews: list[dict[str, Any]] = []
        orders, limits = config.orders, config.limits
        first = 0
        decision = "continue"
        while True:
            state = job_info(job_id)["status"]["state"]
            if state != previous_state:
                print(state, flush=True)
                previous_state = state
            if state in TERMINAL:
                return
            checkpoint = min(first + config.checkpoint_size, len(orders))
            if decision != "continue" or not stored(batch, f"{LABEL}/ready-{checkpoint}"):
                await asyncio.sleep(2)
                continue
    
            group = orders[first:checkpoint]
            spend = estimated_spend(start, job_id, limits, price)
            if spend + len(group) * REVIEW_RESERVE > limits.budget_usd:
                decision = "budget_limit"
            else:
                await review_checkpoint(batch, job_id, group, judge, reviews, limits.min_acceptance)
                spend = estimated_spend(start, job_id, limits, price)
                decision = decide(config, spend, reviews, checkpoint == len(orders))
            if decision != "continue":
                write_json(batch.folder / "stop.json", decision)
            batch.s3.put_object(
                Bucket=batch.bucket,
                Key=f"{batch.prefix}/{LABEL}/decision-{checkpoint}",
                Body=decision.encode(),
            )
            first = checkpoint
    
    
    async def run_with_limits(
        batch: SpotBatch,
        orders: list[Order],
        budget_usd: float,
        timeout_minutes: float,
        min_acceptance: float,
        spot_rate: float,
        price: LLMPrice,
        *,
        checkpoint_size: int = DEFAULT_CHECKPOINT_SIZE,
    ) -> dict[str, Any]:
        """Run one Spot worker under budget, wall-clock and acceptance limits."""
        limits = Limits(
            budget_usd=budget_usd,
            timeout_minutes=timeout_minutes,
            min_acceptance=min_acceptance,
            spot_rate=spot_rate,
        )
        check_inputs(orders, checkpoint_size, limits, price)
        report = finished_run(batch, orders, limits, checkpoint_size, price)
        if report is not None:
            return report
        check_budget(len(orders), limits)
        await check_judge_account()
        judge = live_judge()
        config = reserve_run(batch, orders, limits, checkpoint_size, price)
        job_id = batch.submit(
            LABEL,
            orders,
            worker_command=f"/app/limited_worker.py /inputs/kids.csv /data/{batch.prefix}/{LABEL}",
            extra_files=(
                (Path(__file__).with_name("limited_worker.py"), "/app/limited_worker.py"),
                (batch.folder / "limits.json", "/inputs/limits.json"),
            ),
        )
        print(f"One Spot Job · {job_id} · {len(orders)} orders", flush=True)
    
        reason = error = None
        timer = asyncio.timeout(config.worker_deadline - time.time())
        try:
            async with timer:
                await monitor_job(batch, job_id, config, price, judge)
        except Exception as exc:
            if isinstance(exc, TimeoutError) and timer.expired():
                reason = "job_timeout"
            else:
                reason = "controller_error"
                error = traceback.format_exc()
                traceback.print_exc()
            cancel_and_wait(job_id, LABEL)
        except BaseException:
            cancel_and_wait(job_id, LABEL)
            raise
    
        summary = build_summary(batch, job_id, config, price, reason, error)
        report = summary.model_dump(mode="json", exclude_unset=True)
        save_json(batch, "summary.json", report)
        return report
    """Run inside the Module 1 image and keep the model warm between quality checks."""
    
    import json
    import signal
    import sys
    import time
    from pathlib import Path
    
    from batch_inference import draw_illustration, load_image_model, load_kids, write_text
    
    
    def checkpoint_decision(output: Path, index: int) -> str:
        """Announce the saved pictures and wait for the notebook's decision."""
        (output / f"ready-{index}").write_text("ready")
        print(f"Waiting for reviews after picture {index}", flush=True)
        decision = output / f"decision-{index}"
        while not decision.exists():
            time.sleep(1)
        result = decision.read_text().strip()
        print(f"Checkpoint {index}: {result}", flush=True)
        return result
    
    
    def run(csv_path: Path, output: Path) -> None:
        """Draw each order and pause after every group, including a short final group."""
        config = json.loads(Path("/inputs/limits.json").read_text())
        remaining = config["worker_deadline"] - time.time()
        if remaining <= 0:
            return
        # SIGALRM's default action terminates the process even if the notebook disconnects.
        signal.setitimer(signal.ITIMER_REAL, remaining)
        kids = load_kids(len(config["orders"]), csv_path)
        checkpoint_size = config["checkpoint_size"]
        model = load_image_model()
        for index, kid in enumerate(kids, 1):
            folder = output / "cards" / kid.id
            folder.mkdir(parents=True, exist_ok=True)
            card = write_text(kid)
            (folder / "card.json").write_text(card.model_dump_json())
            draw_illustration(model, card.image_prompt).save(folder / "illustration.png")
            print(f"Saved {index}/{len(kids)}: {kid.name}", flush=True)
            if index % checkpoint_size == 0 or index == len(kids):
                if checkpoint_decision(output, index) != "continue":
                    return
    
    
    if __name__ == "__main__":
        run(Path(sys.argv[1]), Path(sys.argv[2]))
    """Run inside the Module 1 container. Pause between pictures for the cancellation demo."""
    
    import signal
    import sys
    from pathlib import Path
    
    from batch_inference import draw_illustration, load_image_model, load_kids, write_text
    
    
    def run(csv_path: Path, output: Path, pause_after: int, order_count: int) -> None:
        """Draw the assigned orders and pause at the cancellation checkpoint."""
        kids = load_kids(order_count, csv_path)
        model = load_image_model()
        for number, kid in enumerate(kids, start=1):
            folder = output / "cards" / kid.id
            folder.mkdir(parents=True, exist_ok=True)
            card = write_text(kid)
            (folder / "card.json").write_text(card.model_dump_json(indent=2))
            picture = draw_illustration(model, card.image_prompt)
            picture.save(folder / "illustration.png")
            print(f"Saved {number}/{len(kids)}: {kid.name} ({kid.id})", flush=True)
            if number == pause_after:
                print("Paused for the demo. Cancel this Job from the notebook.", flush=True)
                signal.pause()
    
    
    if __name__ == "__main__":
        run(Path(sys.argv[1]), Path(sys.argv[2]), int(sys.argv[3]), int(sys.argv[4]))
    rg: wan-server.py: No such file or directory (os error 2)
    local_serverless.py:37:def timeout_seconds(value):
    local_serverless.py:69:def resolve_model(name="", image=""):
    local_serverless.py:85:class Endpoint:
    local_serverless.py:174:def agent_endpoints():
    local_serverless.py:181:def delete_agent_endpoints():
    local_serverless.py:191:def start_endpoint(
    local_serverless.py:235:class Job:
    local_serverless.py:338:                    for chunk in response.iter_content(1024 * 1024):
    local_serverless.py:342:                (stage / name).write_text(json.dumps(data, indent=2), encoding="utf-8")
    local_agent_utils.py:17:class LocalChatModel(OpenAIChatModel):
    local_agent_utils.py:31:def ollama_model(name):
    local_agent_utils.py:41:def lesson_model():
    local_agent_utils.py:45:def image_judge_for(review_type, instructions, model_name=JUDGE_MODEL):
    local_agent_utils.py:56:async def judge(agent, image, **kwargs):
    sana-server.py:12:from starlette.concurrency import run_in_threadpool
    sana-server.py:19:DEVICE = "mps"
    sana-server.py:24:def load_model():
    sana-server.py:26:    pipeline = SanaPipeline.from_pretrained(MODEL, dtype=torch.float16, local_files_only=True)
    sana-server.py:28:    torch.mps.synchronize()
    sana-server.py:32:def unload_model():
    sana-server.py:36:    torch.mps.synchronize()
    sana-server.py:37:    torch.mps.empty_cache()
    sana-server.py:41:async def lifespan(app):
    sana-server.py:49:        await run_in_threadpool(app.state.gpu.close)
    sana-server.py:55:class ImageRequest(BaseModel):
    sana-server.py:58:    size: str = "1024x1024"
    sana-server.py:61:    num_inference_steps: int = 20
    sana-server.py:62:    guidance_scale: float = 4.5
    sana-server.py:67:class ImageBatch(BaseModel, extra="forbid"):
    sana-server.py:72:    num_inference_steps: int = Field(default=20, gt=0)
    sana-server.py:73:    guidance_scale: float = 4.5
    sana-server.py:92:def validate_job(request):
    sana-server.py:102:def infer(req, width, height, check_cancelled=None):
    sana-server.py:119:                width=width, height=height, num_inference_steps=req.num_inference_steps,
    sana-server.py:120:                guidance_scale=req.guidance_scale, generator=generator,
    sana-server.py:125:        torch.mps.synchronize()
    sana-server.py:131:def execute_job(batch, directory, check_cancelled, completed_item):
    sana-server.py:150:async def health():
    sana-server.py:155:def generate(req: ImageRequest):
    Python 3.12.16
    ✓ • 0ms

## Activity

    $ cd 02-*/code; ls *.py; sed -n '15,23p;41,48p;67,149p' sana-server.py; cat local_agent_utils.py; sed -n '235,309p' local_serverless.py; cd ../..; find . -iname '*wan*py' -o -name batch_inference.py; head -1 examples/mediafactory/data/kids.csv; cd 03-*; rg '^#|[Rr]etry|[Ff]ailed' 0*.md RECORDING-NOTES.md; python3 - <<'PY'
        import glob,json
        for f in glob.glob('code/*ipynb'):
         print(f)
         for c in json.load(open(f))['cells']:
          s=''.join(c['source'])
          print('\n'.join(l for l in s.splitlines() if l and not l.startswith((' ','#','print','display'))) if c['cell_type']=='code' else s.split('\n')[0][:60])
        for f in glob.glob('assets/*/*.json'):print(f,list(json.load(open(f))))
        PY
    agent_utils.py
    gen.py
    gpu_job_manager.py
    gpu_utils.py
    job_gen.py
    local-services.py
    local_agent_utils.py
    local_config.py
    local_memory.py
    local_serverless.py
    local_workflow.py
    sana-server.py
    sana-test.py
    smoke-local.py
    test-agent.py
    test_local_jobs.py
    wan-mps-server.py
    wan-test.py
    from local_config import MANAGED_DIFFUSION, SANA_MODEL, SANA_URL, loopback_address
    from local_memory import diffusion_slot
    
    MODEL = SANA_MODEL
    DEVICE = "mps"
    PORT = 8001
    pipe = None
    
    
    async def lifespan(app):
        app.state.gpu = GPUJobManager(
            "sana", DEVICE, load_model, unload_model, execute_job,
            slot=diffusion_slot if MANAGED_DIFFUSION else None,
        )
        try:
            yield
        finally:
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
    """Ollama models and multimodal structured-output judging for Homework 2."""
    
    import mimetypes
    from contextlib import asynccontextmanager
    
    import httpx
    from openai import AsyncOpenAI
    from pydantic_ai import Agent, BinaryContent, NativeOutput
    from pydantic_ai.models.openai import OpenAIChatModel
    from pydantic_ai.providers.openai import OpenAIProvider
    
    from agent_utils import NamedCallback, show_gallery
    from local_config import AGENT_MODEL, JUDGE_MAX_TOKENS, JUDGE_MODEL, OLLAMA_URL, loopback_address
    from local_memory import agent_slot
    
    
    class LocalChatModel(OpenAIChatModel):
        async def request(self, messages, model_settings, model_request_parameters):
            # The lease covers just the model request. Tools run after it is released
            # and can safely wait on a diffusion Job that needs the same lease.
            async with agent_slot():
                return await super().request(messages, model_settings, model_request_parameters)
    
        @asynccontextmanager
        async def request_stream(self, *args, **kwargs):
            async with agent_slot():
                async with super().request_stream(*args, **kwargs) as response:
                    yield response
    
    
    def ollama_model(name):
        loopback_address(OLLAMA_URL)
        client = AsyncOpenAI(
            base_url=OLLAMA_URL,
            api_key="ollama",
            http_client=httpx.AsyncClient(trust_env=False, timeout=600),
        )
        return LocalChatModel(name, provider=OpenAIProvider(openai_client=client))
    
    
    def lesson_model():
        return ollama_model(AGENT_MODEL)
    
    
    def image_judge_for(review_type, instructions, model_name=JUDGE_MODEL):
        return Agent(
            model=ollama_model(model_name),
            name="image_judge",
            output_type=NativeOutput(review_type, strict=False),
            instructions=instructions,
            model_settings={"temperature": 0, "max_tokens": JUDGE_MAX_TOKENS},
            retries=2,
        )
    
    
    async def judge(agent, image, **kwargs):
        media_type, _ = mimetypes.guess_type(image.name)
        return await agent.run(
            ["Review this image.", BinaryContent(data=image.read_bytes(), media_type=media_type)],
            **kwargs,
        )
    class Job:
        """A remote finite workload. The timeout bounds polling on this client."""
    
        def __init__(self, name, model, request, timeout="1h", *, keyframe=None):
            self.name = name
            self.model = model
            self.url = SERVERS[model].rstrip("/") + JOBS_PATH
            self.timeout = timeout_seconds(timeout)
            self.request = dict(request)
            self.keyframe = Path(keyframe) if keyframe is not None else None
            self._keyframe_data = None
            self.record = {"metadata": {"name": name}, "status": {"state": "NEW"}}
    
        @property
        def id(self):
            return self.record["metadata"].get("id")
    
        @property
        def status(self):
            return self.record["status"]["state"]
    
        def _call(self, method, suffix="", *, timeout=10, **kwargs):
            response = requests.request(method, self.url + suffix, timeout=timeout, **kwargs)
            response.raise_for_status()
            return response
    
        def _resource(self):
            if not self.id:
                raise RuntimeError("Call create() to submit the Job first")
            return "/" + self.id
    
        def create(self):
            if self.id:
                raise RuntimeError(f"Job {self.id} was already submitted")
            payload = dict(self.request)
            if self.keyframe is not None:
                with self.keyframe.open("rb") as stream:
                    self._keyframe_data = stream.read(18_000_001)
                if len(self._keyframe_data) > 18_000_000:
                    raise ValueError("Keyframe must be at most 18 MB")
                payload["image_b64"] = base64.b64encode(self._keyframe_data).decode("ascii")
            self.record = self._call(
                "POST", json={"name": self.name, "request": payload}, timeout=30,
            ).json()
            return self
    
        def get(self, quiet=False, *, timeout=10):
            self.record = self._call("GET", self._resource(), timeout=timeout).json()
            return self
    
        def wait(self, timeout=None, *, quiet=False, interval=10):
            if timeout == 0:
                return self.get(quiet=quiet)
            if interval <= 0:
                raise ValueError("Polling interval must be positive")
            deadline = time.monotonic() + (self.timeout if timeout is None else timeout_seconds(timeout))
            self._resource()
            last_error = None
            while self.status not in FINAL:
                remaining = deadline - time.monotonic()
                if remaining <= 0:
                    raise TimeoutError(f"Stopped waiting for Job {self.id}; it may still run") from last_error
                try:
                    self.get(quiet=True, timeout=min(remaining, 10))
                except (requests.ConnectionError, requests.Timeout) as exc:
                    last_error = exc
                else:
                    last_error = None
                if self.status not in FINAL:
                    time.sleep(max(0, min(interval, deadline - time.monotonic())))
            return self
    
        def cancel(self, *, quiet=False):
            self._resource()
            self.record = self._call("POST", "/cancel", json={"id": self.id}).json()
    ./01-consistent-media-generation-on-serverless-gpus/code/batch_inference.py
    ./02-multi-agent-media-workflows/code/wan-test.py
    ./02-multi-agent-media-workflows/code/wan-mps-server.py
    ./02-multi-agent-media-workflows/code/wan-server/wan-test.py
    ./02-multi-agent-media-workflows/code/wan-server/wan-server.py
    id,name,age,wishlist
    RECORDING-NOTES.md:# Module 3 recording notes
    RECORDING-NOTES.md:## Switching accounts
    RECORDING-NOTES.md:## 3.1 Batch Jobs
    RECORDING-NOTES.md:### Before you launch Emma’s first Job
    RECORDING-NOTES.md:## 3.2 Interrupt and resume
    RECORDING-NOTES.md:## 3.3 Recording walkthrough
    RECORDING-NOTES.md:## 3.4 Recording walkthrough
    RECORDING-NOTES.md:| Sofia’s failed-record test | “An empty wishlist is a bad order. We catch it before renting a GPU. I broke a copy so Sofia’s original paint-set order still goes to the worker.” |
    01-batch-jobs.md:# 3.1 Batch Generation with Serverless Jobs
    01-batch-jobs.md:## One Job: submit, check status, get the output
    01-batch-jobs.md:# Set RUN_NAME to the run ID printed by setup.
    01-batch-jobs.md:Look for `illustration 1/1 k01` in the log. When the Job reaches `COMPLETED`, open `s3://<bucket>/runs/03-batch-media-generation-at-scale/<run-id>/emma/cards/k01/illustration.png`. The notebook displays this same object. If Emma’s Job failed, check its log before starting the other two.
    01-batch-jobs.md:## Quotas set how many Jobs run at once
    01-batch-jobs.md:## Split a small batch across parallel Jobs
    01-batch-jobs.md:## Collect results and track completed records
    01-batch-jobs.md:A Job can stop after writing some pictures. To collect results, the notebook visits the expected bucket key for each child and tries to open the PNG. Each row in `summary.json` carries the child ID, Job ID, and either the image URI or a failure reason. The gallery leaves a gap if an image is missing. A missing file and an invalid file both count as failed.
    01-batch-jobs.md:## Practice: trace one order through the batch
    01-batch-jobs.md:Find Lucas in the gallery, open the URI from his summary row, and match his Job ID to the shard that contains him. Check that completed plus failed equals 25. If any orders failed, use their reasons and Job logs to make a list of just the IDs you would send to a recovery Job.
    03-optimizing-cost.md:# 3.3 Reducing Media Generation Costs
    03-optimizing-cost.md:## What does each Job get?
    03-optimizing-cost.md:In the one-child setup, five Jobs start together. The controller waits for **all five** to finish before it submits the next group. That repeats across five groups, and each of the 25 Jobs pays its own startup and load time. A single slow Job holds back the next group. Viktor’s Job stopped before it saved a usable picture, so the recovery Job adds time and cost as well. This notebook retries **at most one missing picture in the one-child setup only**. The five-child and 25-child setups report missing pictures without automatically retrying them.
    03-optimizing-cost.md:## Most of the time went into getting ready
    03-optimizing-cost.md:## What does a picture you can send cost?
    03-optimizing-cost.md:## Practice: change the deadline
    02-spot-and-interruption.md:# 3.2 Spot GPUs and Surviving Interruptions
    02-spot-and-interruption.md:## Why a Spot worker can disappear
    02-spot-and-interruption.md:## Cancel after a complete picture reaches the bucket
    02-spot-and-interruption.md:## Give the second Job only the missing children
    02-spot-and-interruption.md:## How much did Spot save?
    02-spot-and-interruption.md:## Capstone extension: give the worker the full list again
    02-spot-and-interruption.md:## Practice: test both sides of the resume check
    04-run-limits.md:# 3.4 Keeping Batch Runs Within Limits
    04-run-limits.md:## Choose the limits before submitting
    04-run-limits.md:## How a warm worker waits for the notebook
    04-run-limits.md:## Read the stop reason
    04-run-limits.md:| Lowercase platform state, such as `failed` or `cancelled` | The Job reached a terminal state before the notebook recorded a checkpoint stop reason. Inspect that Job’s logs. |
    04-run-limits.md:## Practice: let the first group through
    code/nb-batch-jobs.ipynb
    # 3.1 · One child, then 25
    ## Check your account
    import json
    import os
    from pathlib import Path
    from IPython.display import Image, display
    from batch_jobs import SpotBatch, contact_sheet, read_rows, wait_for_jobs
    from lesson_runs import live_id, previous_report, remember_run
    LIVE = True
    run_name = "lesson31-run1"
    run_name = os.getenv("COURSE_RUN_ID") or run_name
    if LIVE:
    else:
    ## Run Emma’s Job
    module1 = Path("../../01-consistent-media-generation-on-serverless-gpus")
    kids = read_rows(module1 / "assets/kids.csv")[:25]
    emma = kids[0]
    original = module1 / "assets/example_runs/h100_k01_illustration.png"
    if LIVE:
    else:
    Open that Job ID in the console. In the logs, look for `illu
    if LIVE:
    ## Split 25 children across two GPUs
    groups = {"kids-01-13": kids[:13], "kids-14-25": kids[13:]}
    for label, children in groups.items():
    Submit both groups before waiting. One worker draws 13 pictu
    if LIVE:
    else:
    for label, job_id in jobs.items():
    states = wait_for_jobs(jobs) if LIVE else report["job_states"]
    ## Find Lucas’s picture
    if LIVE:
    for card in report["records"]:
    Each finished Job releases its GPU. If you stop the notebook
    code/nb-batch-costs.ipynb
    # 3.3 · How many GPUs would you book?
    import json
    import os
    from pathlib import Path
    from IPython.display import display
    import batch_costs as costs
    from batch_jobs import SpotBatch, read_rows
    from lesson_runs import live_id, previous_report, remember_run
    from module2 import LLMPrice
    module1 = Path("../../01-consistent-media-generation-on-serverless-gpus")
    deadline_minutes = 10
    kids = read_rows(module1 / "assets/kids.csv")[:25]
    for kid in [kids[0], kids[3]]:
    ### Prices and assumptions
    spot_rate = 0.85  # USD per H100-hour
    judge_price = LLMPrice(input_per_m=0.10, output_per_m=0.30)  # USD per million tokens
    parallel = 5
    ## Check your account
    LIVE = False
    run_name = "course-example"
    run_name = os.getenv("COURSE_RUN_ID") or run_name
    if LIVE:
    else:
    ## Give each worker a list
    groups = {
    }
    for jobs in groups.values():
    ## Who made the handoff?
    if LIVE:
    ## Would you send these two pictures?
    costs.show_examples([kids[0], kids[3]], folder=folder)
    for review in report["runs"]["five"][0]["pictures"]:
    ## What did a keeper cost?
    
    Which setups delivered all 25 drafts by the deadline? Among
    ### Repeating the experiment
    code/nb-run-limits.ipynb
    # 3.4 · One Spot Job with limits
    import json
    import os
    from pathlib import Path
    from batch_costs import check_judge_account
    from batch_jobs import SpotBatch, read_rows
    from lesson_runs import live_id, previous_report, remember_run
    from module2 import LLMPrice
    from run_limits import run_with_limits, validate_order
    ## Check your account
    LIVE = False
    run_name = "course-example"
    run_name = os.getenv("COURSE_RUN_ID") or run_name
    if LIVE:
    else:
    ### Prices and assumptions
    spot_rate = 0.85  # USD per H100-hour
    judge_price = LLMPrice(input_per_m=0.10, output_per_m=0.30)  # USD per million tokens
    ## 1. Set the limits
    budget_usd = 0.25  # Check estimated spend before submission and at each checkpoint.
    timeout_minutes = 10  # Start the deadline before provisioning and enforce it while the Job runs.
    min_acceptance = 0.70  # Check the cumulative pass rate after each group of reviews.
    orders = read_rows(Path("../../01-consistent-media-generation-on-serverless-gpus/assets/kids.csv"))[:25]
    ## 2. Test one failed record
    try:
    except ValueError as error:
    else:
    ## 3. Start the Job and watch the first checkpoint
    if LIVE:
    for picture in report["reviews"]:
    ## 4. Read the run summary
    if report["acceptance_rate"] is not None:
    if LIVE:
    Read the stop reason alongside the acceptance floor, time an
    code/nb-spot-resume.ipynb
    # 3.2 · Stop after five pictures
    ## Check your account
    import json
    import os
    from pathlib import Path
    from IPython.display import Image, display
    from batch_jobs import SpotBatch, read_rows, wait_for_jobs
    from lesson_runs import live_id, previous_report, remember_run
    from spot_resume import (
    )
    kids = read_rows(Path("../../01-consistent-media-generation-on-serverless-gpus/assets/kids.csv"))[:25]
    LIVE = True
    run_name = "lesson32-run1"
    run_name = os.getenv("COURSE_RUN_ID") or run_name
    if LIVE:
    else:
    ### Prices and assumptions
    spot_rate = 0.79
    regular_rate = 4.50
    ## 1. Give the worker all 25 names
    pause_after = 5
    if LIVE:
    else:
    if LIVE:
    ## 2. Cancel the Job
    if LIVE:
    else:
    The saved PNG is the checkpoint. We open each file to check
    ## 3. Resume with the missing names
    remaining = [kid for kid in kids if kid["id"] not in before]
    if not 0 < len(remaining) < len(kids):
    if LIVE:
    else:
    if state != "COMPLETED":
    ## 4. Did we redraw anyone?
    if LIVE:
    else:
    redrawn = sorted(drawn.intersection(before))
    expected = {kid["id"] for kid in remaining}
    assert drawn == expected, "The resume Job drew a different set of orders than assigned."
    assert expected == set(resumed), "The saved resume pictures differ from the assigned orders."
    assert originals == before, "The original pictures changed after the resume Job."
    assert not redrawn, f"The resume Job redrew completed orders: {redrawn}"
    ### Save the run summary
    if LIVE:
    Set `LIVE = False` and keep the same run name to replay your
    assets/run-limits/recording.json ['acceptance_rate', 'accepted', 'created', 'elapsed_seconds', 'ended', 'estimated_cost_usd', 'estimated_gpu_usd', 'estimated_judge_usd', 'generated', 'generated_ids', 'generation_failures', 'job_id', 'job_state', 'judge_model', 'judge_usd_per_million', 'limits', 'not_accepted', 'queued', 'reviewed', 'reviews', 'run_id', 'stop_reason', 'time_basis', 'unstarted', 'unstarted_ids']
    assets/batch-costs/recording.json ['run_id', 'judge_model', 'price_catalog', 'rubric', 'spot_usd_per_hour', 'judge_usd_per_million', 'runs', 'summary', 'initial_reviews']
    ✓ • 36ms

## Activity

    $ cd 02-*/code; rg -n 'def |queue|rmtree|Temporary|state =|409|load_model|unload|thread' gpu_job_manager.py; rg 'MODEL|MANAGED' local_config.py; rg -n 'def |unload' local_memory.py; rg 'GPUJobManager|DEVICE|class .*Job' wan*/*server.py wan-mps-server.py; rg -l 'local_agent_utils|local_serverless' *.ipynb; cd ../../01-*/code; rg -n 'def |MODEL|512|seed|steps|guidance|^import |^from ' batch_inference.py; cd ../../03-*/code; cat lesson_runs.py limits_models.py; sed -n '37,65p;251,305p' run_limits.py; /Volumes/Patriot/Users/peter/Downloads/anaconda3/envs/ai-studio/bin/python -B - <<'PY'
        import csv,glob,importlib.util,ast,json
        for m in ['nbformat','boto3','botocore','pydantic_ai','dotenv','PIL']:print(m,bool(importlib.util.find_spec(m)))
        for f in glob.glob('*.py'):ast.parse(open(f).read())
        for f in ['../../examples/mediafactory/data/kids.csv',glob.glob('../../01-*/assets/kids.csv')[0]]:
         r=list(csv.DictReader(open(f)));print(f,len(r),len(set(x['id'] for x in r)),r[0].keys())
        for f in glob.glob('../assets/*/*.json'):
         a=json.load(open(f));print(a.get('stop_reason'),a.get('accepted'),[(k,v['accepted'],v['jobs']) for k,v in a.get('summary',{}).items()])
        PY
    5:import threading
    24:def timestamp():
    45:    queued_at: float = field(default_factory=time.monotonic)
    50:    directory: tempfile.TemporaryDirectory | None = None
    54:    def status(self):
    59:    def __init__(self, server, device, load, unload, execute, *, slot=None):
    63:        self.unload = unload
    66:        self.condition = threading.Condition()
    68:        self.queue = deque()
    73:        self.worker = threading.Thread(
    78:    def status(self):
    84:                phase=self.phase, active_job=self.active, queued_jobs=len(self.queue),
    89:    def _stage(self, needs_model=True):
    103:                        self.phase = "unloading"
    107:                    self.unload()
    109:    def run_sync(self, operation, *, phase="generating", needs_model=True, metrics=None):
    111:            if self.closing or self.phase != "idle" or self.queue:
    133:    def unload_model(self):
    134:        def unload():
    137:            self.unload()
    139:        self.run_sync(unload, phase="unloading", needs_model=False)
    141:    def _ensure_model(self, next_phase):
    151:    def submit(self, name, request, total):
    161:                          "phase": "queued", "progress": {"completed": 0, "total": total}},
    164:            self.queue.append(job_id)
    168:    def _get(self, job_id):
    174:    def get(self, job_id):
    178:    def list(self):
    182:    def cancel(self, job_id):
    186:                self.queue.remove(job_id)
    192:    def delete(self, job_id):
    197:                raise HTTPException(409, "Cancel and wait before deleting an active Job")
    199:                raise HTTPException(409, "Artifact download in progress")
    211:    def _completed(self, job_id):
    214:            raise HTTPException(409, "Job results are unavailable")
    217:    def result(self, job_id):
    222:    def artifact(self, job_id, name):
    235:    def _finish(self, work, state, details=None):
    240:            "queue_s": (work.started if work.started is not None else ended) - work.queued_at,
    244:            "total_s": ended - work.queued_at,
    250:    def _worker(self):
    254:                    lambda: self.closing or (self.queue and self.phase == "idle")
    258:                job_id = self.queue.popleft()
    266:    def _run(self, job_id, work):
    267:        def check_cancelled():
    272:        def completed_item(seconds):
    296:                work.directory = tempfile.TemporaryDirectory(prefix=f"{job_id}-")
    307:            state = "CANCELLED"
    310:            state = "FAILED" if error_code == "GenerationFailed" else "ERROR"
    314:                if state == "COMPLETED" and work.status["state"] == "CANCELLING":
    315:                    state = "CANCELLED"
    321:    def close(self):
    324:            for job_id in list(self.queue):
    334:                self.unload()
    341:def install_job_routes(app: FastAPI, validate, model_id):
    342:    def manager():
    346:    async def status():
    350:    def models():
    358:    @app.post("/model/unload", status_code=204)
    359:    def unload_model():
    360:        manager().unload_model()
    364:    def submit(body: Submission):
    369:    def list_jobs():
    373:    def cancel(body: Cancellation):
    377:    def get(job_id: str):
    381:    def delete(job_id: str):
    386:    def result(job_id: str):
    390:    def artifact(job_id: str, name: str):
    AGENT_MODEL = os.getenv("LOCAL_AGENT_MODEL", "gpt-oss:20b")
    JUDGE_MODEL = os.getenv("LOCAL_JUDGE_MODEL", "qwen3-vl:4b")
    SANA_MODEL = os.getenv("LOCAL_SANA_MODEL", "Efficient-Large-Model/Sana_1600M_1024px_diffusers")
    WAN_MODEL = os.getenv("LOCAL_WAN_MODEL", "Wan-AI/Wan2.2-TI2V-5B-Diffusers")
    MANAGED_DIFFUSION = os.getenv("LOCAL_MANAGED_DIFFUSION") == "1"
    14:async def agent_slot():
    26:def unload_ollama():
    31:        def loaded():
    52:def diffusion_slot():
    55:        unload_ollama()
    wan-server/wan-server.py:from gpu_job_manager import GPUJobManager, install_job_routes
    wan-server/wan-server.py:MODEL, DEVICE, slot, BIND = globals().get(
    wan-server/wan-server.py:    if DEVICE == 'mps':
    wan-server/wan-server.py:    print('GPU:', DEVICE, flush=True)
    wan-server/wan-server.py:    pipeline.to(DEVICE)
    wan-server/wan-server.py:    getattr(torch, DEVICE).synchronize()
    wan-server/wan-server.py:    getattr(torch, DEVICE).synchronize()
    wan-server/wan-server.py:    getattr(torch, DEVICE).empty_cache()
    wan-server/wan-server.py:    app.state.gpu = GPUJobManager('wan', DEVICE, load_model, unload_model, execute_job, slot=slot)
    wan-server/wan-server.py:class VideoJob(VideoRequest):
    wan-server/wan-server.py:    if DEVICE == "cuda":
    wan-server/wan-server.py:        getattr(torch, DEVICE).synchronize()
    wan-server/wan-server.py:            getattr(torch, DEVICE).synchronize()
    04-judge-loop.ipynb
    03-gpu-tools.ipynb
    1:"""Lesson 04: Santa's gift cards as a batch pipeline: one GPU, six steps, N kids.
    20:from __future__ import annotations
    22:import csv
    23:import gc
    24:import shutil
    25:import statistics
    26:import subprocess
    27:import tempfile
    28:import time
    29:import wave
    30:from collections.abc import Callable, Iterator, Sequence
    31:from contextlib import contextmanager
    32:from datetime import datetime, timezone
    33:from enum import StrEnum
    34:from pathlib import Path
    35:from typing import TYPE_CHECKING, Annotated, Any, Literal
    37:import typer
    38:from PIL import Image, ImageDraw, ImageFont, ImageOps
    39:from pydantic import BaseModel, Field, computed_field
    40:from rich.console import Console
    42:from common import load_pipeline
    43:from models import KOKORO, SANA, WAN_I2V
    68:def log(message: str) -> None:
    77:    """The pipeline's steps, in the order run() does them."""
    103:    """Everything the later steps need for one kid; saved as cards/<id>/card.json."""
    121:    def median_s(self) -> float | None:
    126:    def total_s(self) -> float:
    155:    steps: dict[Step, StepMetrics]
    158:def load_kids(n: int, path: Path = KIDS_CSV) -> list[KidProfile]:
    165:def read_card(folder: Path) -> CardText:
    173:def write_text(kid: KidProfile) -> CardText:
    188:def load_image_model() -> SanaPipeline:
    193:def draw_illustration(pipe: SanaPipeline, prompt: str) -> Image.Image:
    194:    """One illustration with the lesson's Sana settings and seed."""
    197:    generator = torch.Generator(device="cuda").manual_seed(SANA.seed)
    204:def render_card(illustration: Image.Image, card: CardText) -> Image.Image:
    213:    draw.text((512, 674), headline, font=title, fill="#b30000", anchor="mm")
    224:        (512, 764), "\n".join(lines), font=body, fill="#2c3e50",
    231:def staged(out: Path) -> Iterator[Path]:
    242:def load_video_model() -> WanImageToVideoPipeline:
    251:def animate(pipe: WanImageToVideoPipeline, illustration: Path, out: Path) -> None:
    258:    generator = torch.Generator(device="cuda").manual_seed(WAN_I2V.seed)
    267:def load_voice() -> KPipeline:
    274:def speak(voice: KPipeline, text: str, out: Path) -> float:
    290:def pick_music(mood: str) -> Path:
    296:def card_seconds(greeting: Path) -> float:
    303:def mix(card: Path, clip: Path, greeting: Path, music: Path, out: Path, seconds: float) -> None:
    333:def free_gpu() -> None:
    341:def gpu_name() -> str | None:
    351:def load_model(step: Step, loader: Callable[[], Any], stats: StepMetrics) -> Any:
    362:def progress(step: Step, i: int, total: int, kid_id: str, stats: StepMetrics) -> Iterator[None]:
    371:def run(
    374:    steps: Sequence[Step] = tuple(Step),
    393:    steps_metrics: dict[Step, StepMetrics] = {Step(s): StepMetrics() for s in steps}
    394:    log(f"{len(kids)} kids from {kids_csv}, steps: {', '.join(steps)}, out: {cards}")
    396:    if Step.TEXT in steps:
    397:        stats = steps_metrics[Step.TEXT]
    403:    if Step.ILLUSTRATION in steps:
    404:        stats = steps_metrics[Step.ILLUSTRATION]
    413:    if Step.CARD in steps:
    414:        stats = steps_metrics[Step.CARD]
    420:    if Step.CLIP in steps:
    421:        stats = steps_metrics[Step.CLIP]
    429:    if Step.GREETING in steps:
    430:        stats = steps_metrics[Step.GREETING]
    438:    if Step.MIX in steps:
    439:        stats = steps_metrics[Step.MIX]
    459:        steps=steps_metrics,
    473:def main(
    487:        typer.Option(help="Run only these steps (repeat the option). Default: all six."),
    """Track unfinished and completed lesson runs on this computer."""
    
    import re
    from pathlib import Path
    from uuid import uuid4
    
    RUNS = Path(__file__).resolve().parent / "runs"
    
    
    def check_name(name: str) -> None:
        if not re.fullmatch(r"[a-z][a-z0-9-]{0,35}[a-z0-9]", name):
            raise ValueError("Use 2–37 lowercase letters, digits or hyphens for the run name.")
    
    
    def live_id(lesson: str, name: str) -> str:
        """Reuse the local ID until the notebook publishes its completed run."""
        check_name(name)
        if name == "course-example":
            raise ValueError("Choose your own run_name for a live run.")
        pointer = RUNS / "in-progress" / lesson / name
        pointer.parent.mkdir(parents=True, exist_ok=True)
        if not pointer.exists():
            run_id = f"{name[:24]}-{uuid4().hex[:12]}"
            temp = pointer.with_name(f".{run_id}.tmp")
            temp.write_text(run_id)
            try:
                # Publish the complete ID only if another kernel hasn't claimed this name.
                pointer.hardlink_to(temp)
            except FileExistsError:
                pass
            else:
                print(f"New run: {run_id}")
                return run_id
            finally:
                temp.unlink()
        run_id = pointer.read_text()
        print(
            f"Resuming unfinished run {run_id}. To start over, cancel its Jobs and use a different run_name."
        )
        return run_id
    
    
    def remember_run(lesson: str, name: str, folder: Path) -> None:
        """Publish the local replay only after its report and pictures are ready."""
        check_name(name)
        report = (folder / "summary.json").resolve(strict=True)
        pointer = RUNS / "replays" / lesson / name
        pointer.parent.mkdir(parents=True, exist_ok=True)
        temp = pointer.with_suffix(f".{uuid4().hex}.tmp")
        temp.write_text(str(report.relative_to(RUNS.resolve())))
        temp.replace(pointer)
        active = RUNS / "in-progress" / lesson / name
        if active.is_file() and active.read_text() == folder.name:
            active.unlink(missing_ok=True)
    
    
    def previous_report(lesson: str, name: str) -> Path:
        check_name(name)
        examples = {"3.3": "batch-costs", "3.4": "run-limits"}
        if name == "course-example" and lesson in examples:
            report = RUNS.parent.parent / "assets" / examples[lesson] / "recording.json"
        else:
            pointer = RUNS / "replays" / lesson / name
            if not pointer.is_file():
                raise FileNotFoundError(
                    f"No completed run for lesson {lesson}, '{name}', on this computer. "
                    "Finish the notebook once with LIVE = True, or select a completed run name."
                )
            report = RUNS / pointer.read_text()
        print("Replaying", report)
        return report.resolve(strict=True)
    """The worker configuration and the JSON evidence saved by lesson 3.4."""
    
    from pydantic import BaseModel
    
    from batch_costs import PictureReview
    from batch_jobs import Order
    from module2 import LLMPrice
    
    DEFAULT_CHECKPOINT_SIZE = 5
    
    
    class Limits(BaseModel):
        """Limits and GPU price supplied in the notebook."""
    
        budget_usd: float
        timeout_minutes: float
        min_acceptance: float
        spot_rate: float
    
    
    class RunConfig(BaseModel):
        """The manifest ties this run name and its checkpoint signals to one set of inputs."""
    
        orders: list[Order]
        limits: Limits
        worker_deadline: float
        checkpoint_size: int = DEFAULT_CHECKPOINT_SIZE
        judge_usd_per_million: LLMPrice
    
    
    class LimitsSummary(BaseModel):
        """The decisions, counts, and cost evidence written to summary.json."""
    
        run_id: str
        job_id: str
        job_state: str
        stop_reason: str
        limits: Limits
        queued: int
        order_ids: list[str]
        generated: int
        generated_ids: list[str]
        generation_failures: int
        reviewed: int
        awaiting_review: int
        accepted: int
        not_accepted: int
        acceptance_rate: float | None
        reviews: list[PictureReview]
        unstarted: int
        unstarted_ids: list[str]
        created: str
        ended: str
        elapsed_seconds: float
        time_basis: str
        judge_model: str
        judge_usd_per_million: LLMPrice
        estimated_gpu_usd: float
        estimated_judge_usd: float
        estimated_cost_usd: float
        error: str | None = None
    def validate_order(order: Order) -> None:
        """Require a wishlist so the judge has something to look for."""
        if not order["wishlist"].strip():
            raise ValueError(f"{order['id']} ({order['name']}): missing wishlist")
    
    
    def check_inputs(
        orders: list[Order], checkpoint_size: int, limits: Limits, price: LLMPrice
    ) -> None:
        """Check every order and limit before reserving a run name or submitting a Job."""
        for order in orders:
            validate_order(order)
        if not orders:
            raise ValueError("Supply at least one order.")
        if len({order["id"] for order in orders}) != len(orders):
            raise ValueError("Each order must have a unique ID.")
        if checkpoint_size < 1:
            raise ValueError("Use at least one picture per checkpoint.")
        if not all(
            math.isfinite(v) and v > 0
            for v in (limits.budget_usd, limits.timeout_minutes, limits.spot_rate)
        ):
            raise ValueError("Budget, timeout and hourly quote must be positive.")
        if not 0 <= limits.min_acceptance <= 1:
            raise ValueError("Set the acceptance floor between zero and one.")
        if not all(math.isfinite(v) and v >= 0 for v in (price.input_per_m, price.output_per_m)):
            raise ValueError("Judge token prices must be finite and nonnegative.")
    
    
    def saved_cards(batch: SpotBatch) -> set[str]:
        """List the card and illustration files that the worker actually saved."""
        prefix = f"{batch.prefix}/{LABEL}/cards/"
        pages = batch.s3.get_paginator("list_objects_v2").paginate(Bucket=batch.bucket, Prefix=prefix)
        return {item["Key"][len(prefix) :] for page in pages for item in page.get("Contents", [])}
    
    
    def build_summary(
        batch: SpotBatch,
        job_id: str,
        config: RunConfig,
        price: LLMPrice,
        reason: str | None,
        error: str | None,
    ) -> LimitsSummary:
        """Count the durable outputs and estimate costs over the observed Job lifetime."""
        job = job_info(job_id)
        state = job["status"]["state"]
        start = datetime.fromisoformat(job["metadata"]["created_at"])
        try:
            end = finished_time(batch, LABEL, job)
            time_basis = "Job creation to terminal timestamp"
        except ValueError:
            end = datetime.now(UTC)
            time_basis = "Job creation to observed terminal state (upper estimate)"
        seconds = (end - start).total_seconds()
        stop_file = batch.folder / "stop.json"
        if reason in (None, "job_timeout") and stop_file.exists():
            reason = json.loads(stop_file.read_text())
        if not reason:
            reason = "job_timeout" if time.time() >= config.worker_deadline else state.lower()
    
        files = saved_cards(batch)
        ids = [o["id"] for o in config.orders]
        generated = [child for child in ids if f"{child}/illustration.png" in files]
        unstarted = [
            child for child in ids if f"{child}/card.json" not in files and child not in generated
        ]
        reviews = saved_reviews(batch, job_id, config.orders)
        accepted = sum(r.verdict == "PASS" for r in reviews)
        gpu = seconds / 3600 * config.limits.spot_rate
        judge = judge_spend(job_id, price)
        report = LimitsSummary(
            run_id=batch.run_id,
            job_id=job_id,
            job_state=state,
            stop_reason=reason,
            limits=config.limits,
            queued=len(ids),
            order_ids=ids,
            generated=len(generated),
            generated_ids=generated,
            generation_failures=len(ids) - len(unstarted) - len(generated),
            reviewed=len(reviews),
            awaiting_review=len(set(generated) - {r.id for r in reviews}),
    nbformat True
    boto3 False
    botocore False
    pydantic_ai True
    dotenv True
    PIL True
    ../../examples/mediafactory/data/kids.csv 200 200 dict_keys(['id', 'name', 'age', 'wishlist'])
    ../../01-consistent-media-generation-on-serverless-gpus/assets/kids.csv 200 200 dict_keys(['id', 'name', 'age', 'wishlist', 'wish', 'greeting', 'prompt'])
    acceptance_rate_below_minimum 3 []
    None None [('one', 12, 26), ('five', 12, 5), ('all', 12, 1)]
    ✓ • 0ms

## Assistant

I found two issues that affect the design. Module 2’s managed mode can unload SANA after each request, and Module 3’s judge rejects images outside 512 × 512. I’ll check the exact model lifecycle, CSV compatibility, and notebook setup before finalizing the plan.

## Activity

    $ sed -n '89,108p;285,321p' 02-*/code/gpu_job_manager.py; rg 'MANAGED_DIFFUSION|SANA' 02-*/code/local-services.*; rg -n 'boto|nebius|^from |^import ' 02-*/code/agent_utils.py | head -25; sed -n '158,186p' 01-*/code/batch_inference.py; rg -n 'local_agent_utils|local_serverless|image_judge_for' 02-*/code/0[34]*ipynb | cut -c1-150 | head; /Volumes/Patriot/Users/peter/Downloads/anaconda3/envs/ai-studio/bin/python -B - <<'PY'
        import glob,csv,nbformat
        a,b=[list(csv.DictReader(open(glob.glob(f)[0]))) for f in ('examples/mediafactory/data/kids.csv','01-*/assets/kids.csv')]
        print(sum(x.items()<=y.items() for x,y in zip(a,b)),sum(all(y[k].strip() for k in ['wish','greeting','prompt']) for y in b))
        for f in glob.glob('03-*/code/*ipynb'):
         n=nbformat.read(f,4);nbformat.validate(n); print(f,len(n.cells))
        PY
        rg '512|1024|20|4.5|seed' 02-*/code/sana-test.py; git rev-parse --short HEAD
        def _stage(self, needs_model=True):
            with (self.slot() if self.slot else nullcontext()):
                try:
                    yield
                except BaseException as exc:
                    if self.slot and needs_model:
                        # An inference exception can retain model tensors in its stack.
                        traceback.clear_frames(exc.__traceback__)
                    raise
                finally:
                    if self.slot and needs_model:
                        # Also clean up partial loads. Release the lease only after
                        # MPS synchronization and cache cleanup have completed.
                        with self.condition:
                            self.phase = "unloading"
                            self.model_loaded = False
                            if self.active:
                                self.jobs[self.active].record["local"]["phase"] = self.phase
                        self.unload()
    
                        work.started = time.monotonic()
                        work.status["started_at"] = timestamp()
                        work.record["local"]["phase"] = "preparing" if self.model_loaded else "loading"
                    error_code = "ModelLoadFailed"
                    if not self.model_loaded:
                        started = time.monotonic()
                        try:
                            self._ensure_model("preparing")
                        finally:
                            work.loading_s = time.monotonic() - started
                    error_code = "ArtifactStorageFailed"
                    work.directory = tempfile.TemporaryDirectory(prefix=f"{job_id}-")
                    with self.condition:
                        check_cancelled()
                        self.phase = "generating"
                        work.status["state"] = "RUNNING"
                        work.record["local"]["phase"] = self.phase
                    error_code = "GenerationFailed"
                    work.artifacts = self.execute(
                        work.request, Path(work.directory.name), check_cancelled, completed_item
                    )
            except JobCancelled:
                state = "CANCELLED"
            except Exception as exc:
                logger.exception("Job %s failed", job_id)
                state = "FAILED" if error_code == "GenerationFailed" else "ERROR"
                details = {"code": error_code, "message": str(exc) or type(exc).__name__}
            finally:
                with self.condition:
                    if state == "COMPLETED" and work.status["state"] == "CANCELLING":
                        state = "CANCELLED"
                    self._finish(work, state, details)
                    self.active = None
                    self.phase = "idle"
                    self.condition.notify_all()
    
        def close(self):
    02-multi-agent-media-workflows/code/local-services.sh:exec "${AI_STUDIO_PYTHON:-${SANA_PYTHON:-/Volumes/Patriot/Users/peter/Downloads/anaconda3/envs/ai-studio/bin/python}}" local-services.py "${1:-start}"
    02-multi-agent-media-workflows/code/local-services.py:from local_config import HF_HOME, MEMORY_LOCK, OLLAMA_URL, SANA_URL, VIDEO_URL, loopback_address
    02-multi-agent-media-workflows/code/local-services.py:        for url in (OLLAMA_URL, SANA_URL, VIDEO_URL):
    02-multi-agent-media-workflows/code/local-services.py:            os.environ, LOCAL_MANAGED_DIFFUSION="1", HF_HOME=HF_HOME,
    8:import base64
    9:import html
    10:import os
    11:from pathlib import Path
    13:from pydantic_ai.messages import FunctionToolCallEvent
    27:            base_url="https://api.tokenfactory.nebius.com/v1/",
    def load_kids(n: int, path: Path = KIDS_CSV) -> list[KidProfile]:
        """The first n kid profiles from the CSV."""
        with path.open(newline="", encoding="utf-8") as f:
            rows = list(csv.DictReader(f))
        return [KidProfile.model_validate(row) for row in rows[:n]]
    
    
    def read_card(folder: Path) -> CardText:
        """The card text that step 1 saved in a kid's folder."""
        return CardText.model_validate_json((folder / "card.json").read_text())
    
    
    # --- 1. text: gifts, wish, mood and the spoken greeting -----------------------------------------
    
    
    def write_text(kid: KidProfile) -> CardText:
        """Copy the wish, greeting and illustration prompt from the kid's row into card.json."""
        return CardText(
            kid=kid,
            gifts=[kid.wishlist],
            wish=kid.wish.strip(),
            mood="warm",
            greeting=kid.greeting.strip(),
            image_prompt=kid.prompt.strip(),
        )
    
    
    # --- 2. illustration: Sana ----------------------------------------------------------------------
    
    02-multi-agent-media-workflows/code/04-judge-loop.ipynb:42:    "found = [p for p in (Path.cwd(), Path.cwd() / \"code\") if (p / \"local_agent_utils.py
    02-multi-agent-media-workflows/code/04-judge-loop.ipynb:43:    "assert found, \"Put local_agent_utils.py next to this notebook, as in 2.3\"\n",
    02-multi-agent-media-workflows/code/04-judge-loop.ipynb:64:    "from local_agent_utils import NamedCallback, image_judge_for, judge, lesson_model, sho
    02-multi-agent-media-workflows/code/04-judge-loop.ipynb:170:    "image_judge = image_judge_for(Review, IMAGE_JUDGE)"
    02-multi-agent-media-workflows/code/04-judge-loop.ipynb:349:    "short_judge = image_judge_for(Review, short_instructions)\n",
    02-multi-agent-media-workflows/code/03-gpu-tools.ipynb:44:    "    \"Run this notebook from the lesson directory with gpu_utils.py and local_serverles
    02-multi-agent-media-workflows/code/03-gpu-tools.ipynb:59:    "from local_agent_utils import NamedCallback, lesson_model, show_gallery\n",
    02-multi-agent-media-workflows/code/03-gpu-tools.ipynb:143:    "import local_serverless as ns\n",
    02-multi-agent-media-workflows/code/03-gpu-tools.ipynb:145:    "from local_serverless import agent_endpoints, start_endpoint, endpoints, running_since
    02-multi-agent-media-workflows/code/03-gpu-tools.ipynb:459:    "from local_serverless import FINAL\n",
    24 200
    03-batch-media-generation-at-scale/code/nb-batch-jobs.ipynb 17
    03-batch-media-generation-at-scale/code/nb-batch-costs.ipynb 18
    03-batch-media-generation-at-scale/code/nb-run-limits.ipynb 16
    03-batch-media-generation-at-scale/code/nb-spot-resume.ipynb 19
    model_id = "Efficient-Large-Model/Sana_1600M_1024px_diffusers"
              f"{torch.mps.current_allocated_memory()/1024**3:.2f} GiB")
              f"{torch.mps.driver_allocated_memory()/1024**3:.2f} GiB")
            height=1024,
            width=1024,
            num_inference_steps=20,
            guidance_scale=4.5,
            generator=torch.Generator("cpu").manual_seed(7)
    14aa8b7
    ✓ • 420ms

## Activity

    $ python3 - <<'PY'
        import csv,glob
        a,b=[{x['id']:x for x in csv.DictReader(open(glob.glob(f)[0]))} for f in ('examples/mediafactory/data/kids.csv','01-*/assets/kids.csv')]
        print(len(a.keys()&b.keys()),list(a)[:4],list(b)[:4])
        for k in next(iter(a.values())):print(k,sum(a[i][k]==b[i][k] for i in a.keys()&b.keys()))
        for i in a:
         if i not in b or not a[i].items()<=b[i].items():print(a[i],b.get(i));break
        PY
        head -30 02-*/code/sana-test.py; cat 02-*/code/local_memory.py | tail -17; rg '^(from|import)' 01-*/code/common.py
    200 ['k01', 'k02', 'k03', 'k04'] ['k01', 'k02', 'k03', 'k04']
    id 200
    name 200
    age 114
    wishlist 24
    {'id': 'k25', 'name': 'Will', 'age': '17', 'wishlist': 'Books'} {'id': 'k25', 'name': 'Will', 'age': '11', 'wishlist': 'a stack of storybooks', 'wish': 'Dear Will, at 11 you are full of wonder. I heard you wished for a stack of storybooks, and my elves are already busy. Merry Christmas!', 'greeting': 'Merry Christmas, Will! Santa heard you wished for a stack of storybooks.', 'prompt': "A magical Christmas storybook illustration, centered composition. The hero object: a stack of storybooks, glowing softly, placed on snow under a starry night sky. Around it: a small decorated Christmas tree, wrapped presents, twinkling lights, gentle falling snow. Warm, vibrant colors, whimsical children's-book art style. No people, no faces, no text, no letters, no signatures, no logos, no brand names, no characters."}
    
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
                    timeout=60,
                )
                response.raise_for_status()
    
            deadline = time.monotonic() + 30
            while loaded():
                if time.monotonic() >= deadline:
                    raise RuntimeError("Ollama models are still resident")
                time.sleep(0.25)
    
    
    @contextmanager
    def diffusion_slot():
        with MEMORY_LOCK.open("a") as lock:
            fcntl.flock(lock, fcntl.LOCK_EX)
            unload_ollama()
            yield
    from __future__ import annotations
    import hashlib
    import json
    import math
    import os
    import statistics
    import time
    import urllib.error
    import urllib.request
    from datetime import datetime, timezone
    from getpass import getpass
    from pathlib import Path
    from typing import TYPE_CHECKING
    from models import SANA, ImageSpec
    ✓ • 0ms

## Assistant

# Module 3 — Phase 1 analysis and implementation plan

**Status: Complete. Ready for your approval.**

I inspected the upstream Module 3 implementation, all four notebooks, nine supporting Python modules, lesson documentation, recorded examples, homework requirements, and the relevant Module 1 and Module 2 local infrastructure.

The local adaptation is feasible on the M6 with 32 GB unified memory. Much of the required infrastructure already exists.

**My recommendation is to extend the existing local infrastructure, retain the upstream notebooks and educational structure, and introduce a persistent filesystem-backed batch execution layer.**

No source files have been modified, dependencies installed, models loaded, or generation jobs submitted.

---

## 1. Executive findings

| Area | Finding | Recommendation |
|---|---|---|
| SANA inference | Existing implementation matches benchmark settings | Reuse |
| Local GPU jobs | Existing asynchronous job manager | Extend |
| Job persistence | Currently held in memory | Add durable state |
| Model residency | Managed mode unloads after each job | Introduce batch-level residency |
| Checkpointing | Upstream has useful recovery mechanisms | Adapt to filesystem |
| Object storage | Hardcoded S3 dependencies | Local storage adapter |
| Image validation | Upstream expects 512 × 512 | Make configurable |
| Quality judge | Existing local Ollama integration | Reuse |
| Cost accounting | Assumes cloud GPU and token pricing | Add local accounting |
| Homework dataset | Prepared and original datasets differ | Prepare original 200 orders |
| Dependencies | `boto3` and `botocore` absent | Isolate cloud imports |
| Database | No compelling requirement yet | Start with JSON and filesystem |

There are three particularly important findings.

1. **The existing managed SANA service unloads its model after each job.** This would significantly undermine batch performance.
2. **The upstream recovery architecture is useful but incomplete for actual process termination.** It depends partly on metrics written at successful worker completion.
3. **The prepared Module 1 dataset cannot safely substitute for the homework dataset.** Although all 200 IDs match, many order attributes differ.

---

## 2. Upstream implementation inventory

[Module 3 directory](./03-batch-media-generation-at-scale/) contains four lessons.

| Lesson | Notebook | Purpose |
|---|---|---|
| 3.1 | [nb-batch-jobs.ipynb](./03-batch-media-generation-at-scale/code/nb-batch-jobs.ipynb) | Submission, partitioning, polling and collection |
| 3.2 | [nb-spot-resume.ipynb](./03-batch-media-generation-at-scale/code/nb-spot-resume.ipynb) | Interruption, checkpointing and recovery |
| 3.3 | [nb-batch-costs.ipynb](./03-batch-media-generation-at-scale/code/nb-batch-costs.ipynb) | Cost optimization and quality evaluation |
| 3.4 | [nb-run-limits.ipynb](./03-batch-media-generation-at-scale/code/nb-run-limits.ipynb) | Budget, deadline and acceptance controls |

### Supporting Python modules

The upstream implementation contains 2,235 lines of supporting Python code.

| File | Lines | Responsibility | Proposed treatment |
|---|---:|---|---|
| [batch_jobs.py](./03-batch-media-generation-at-scale/code/batch_jobs.py) | 357 | Submission, polling, collection | Backend adapter |
| [spot_resume.py](./03-batch-media-generation-at-scale/code/spot_resume.py) | 250 | Interruption and fingerprinting | Reuse and extend |
| [batch_costs.py](./03-batch-media-generation-at-scale/code/batch_costs.py) | 453 | Scheduling, reviews and cost | Adapt |
| [run_limits.py](./03-batch-media-generation-at-scale/code/run_limits.py) | 384 | Supervisory controller | Adapt |
| [limits_models.py](./03-batch-media-generation-at-scale/code/limits_models.py) | 61 | Pydantic configuration and reports | Mostly reuse |
| [module2.py](./03-batch-media-generation-at-scale/code/module2.py) | 121 | Vision judge and usage receipts | Local judge adapter |
| [lesson_runs.py](./03-batch-media-generation-at-scale/code/lesson_runs.py) | 71 | Run identities and replay | Reuse |
| [limited_worker.py](./03-batch-media-generation-at-scale/code/limited_worker.py) | 48 | Checkpoint-controlled worker | Preserve cloud implementation |
| [pause_worker.py](./03-batch-media-generation-at-scale/code/pause_worker.py) | 28 | Intentional interruption | Preserve cloud implementation |

The bundled recordings for Lessons 3.3 and 3.4 should remain available as reference examples.

---

## 3. Lesson-by-lesson analysis

### 3.1 — Batch generation with serverless jobs

The upstream workflow is:

```text
25 prepared orders
        │
        ├── Emma demonstration job
        │
        ├── Job A — 13 orders
        │
        └── Job B — 12 orders
                    │
              Poll job states
                    │
              Collect artifacts
                    │
              summary.json
```

The main interface is `SpotBatch`.

It handles:

- Nebius CLI account discovery.
- Bucket and region discovery.
- CSV shard creation.
- GPU job submission.
- Job receipt persistence.
- Image retrieval.
- Result collection.
- Summary publication.

The actual generation worker comes from Module 1:

[batch_inference.py](./01-consistent-media-generation-on-serverless-gpus/code/batch_inference.py)

It executes two steps:

```bash
--step text --step illustration
```

The text step copies prepared fields into `card.json`. It does not require an LLM call.

The illustration step uses SANA.

#### Submission and lifecycle

Upstream uses:

```text
nebius ai job create
nebius ai job get
nebius ai job cancel
nebius ai job get-by-name
```

Its terminal states are:

```python
{
    "COMPLETED",
    "CANCELLED",
    "CANCELED",
    "FAILED",
    "ERROR",
    "DELETING",
}
```

Jobs have a one-hour execution timeout, with a 75-minute polling deadline. Normal polling occurs every 15 seconds.

The `submit_once()` implementation already provides useful protection against duplicate notebook submissions. It creates an exclusive receipt before submission and attempts reconciliation if interrupted before receiving the job ID.

**We should preserve this behavior.**

#### Local adaptation

Both logical jobs can be submitted immediately while the M6 executes them sequentially.

```text
Job A     RUNNING     13 orders
Job B     QUEUED      12 orders
```

After Job A completes:

```text
Job A     COMPLETED
Job B     RUNNING
```

The model remains resident between these jobs.

The resulting report should show two submitted logical jobs, one peak executing job, and zero simultaneous inference overlap.

---

### 3.2 — Spot GPUs and surviving interruptions

This lesson provides the foundation for our recovery implementation.

The upstream flow is:

1. Submit 25 orders.
2. Generate five illustrations.
3. Pause the worker.
4. Cancel its Nebius job.
5. Identify valid saved PNG files.
6. Calculate SHA-256 fingerprints.
7. Submit only missing orders.
8. Read the replacement worker’s actual generation timings.
9. Verify completed illustrations remain unchanged.

The existing `fingerprints()` function performs several valuable checks:

- PNG format verification.
- Pillow integrity verification.
- Complete PNG end marker verification.
- Full pixel decoding.
- SHA-256 calculation.
- Modification timestamp capture.

The notebook subsequently checks that the resumed worker drew exactly the expected orders and that the original fingerprints remain unchanged.

**This is a strong foundation that we should retain.**

#### How upstream detects interruptions

The implementation recognizes terminal job states and inspects available artifacts.

Lesson 3.3 also examines Nebius operation history for startup failures containing:

```text
startup was interrupted
```

The upstream implementation does not provide a general-purpose automatic recovery scheduler.

| Situation | Upstream behavior |
|---|---|
| Planned interruption | Cancel and submit missing records |
| Early Spot termination with saved pictures | Recover available pictures |
| Termination before first picture | Raise an error in the demonstration |
| Failed single-picture job in Lesson 3.3 | Retry at most one missing picture |
| Failed larger shard in Lesson 3.3 | Report missing pictures |
| Notebook restart | Reuse receipts and saved evidence |

#### Important limitation

Upstream `drawn_order_ids()` depends on:

```text
metrics_batch.json
    steps
        illustration
            latency_s
```

The standard worker writes this file when it finishes.

An abruptly terminated worker may leave valid illustrations without final metrics.

For local recovery, I recommend persisting per-record timing and completion information immediately after each illustration and constructing the compatible `metrics_batch.json` from those records.

---

### 3.3 — Reducing media generation costs

This notebook compares three strategies using the same 25 orders.

| Strategy | Logical jobs | Images per job |
|---|---:|---:|
| One | 25 | 1 |
| Five | 5 | 5 |
| All | 1 | 25 |

The upstream implementation allows five concurrent jobs and submits them in waves.

Its recorded example contains:

| Strategy | Actual attempts | Accepted illustrations |
|---|---:|---:|
| One | 26 | 12 |
| Five | 5 | 12 |
| All | 1 | 12 |

The additional attempt was a recovery job.

The lesson calculates:

- Startup and model-loading time.
- Drawing time.
- GPU hours.
- Elapsed wall time.
- Judge token consumption.
- GPU and judge cost.
- Acceptance rate.
- Cost per accepted illustration.

#### Implication for the M6

The cloud lesson measures the effect of repeated model initialization across independent GPU jobs.

Our persistent local worker changes that relationship significantly.

I recommend retaining both educational comparisons:

- **Measured local execution:** Compare logical batch sizes while keeping SANA resident.
- **Calculated cold-start comparison:** Use measured model-loading and inference times to demonstrate the cost of reloading for each batch.

This preserves the lesson without deliberately spending hours repeating unnecessary model loads.

---

### 3.4 — Keeping batch runs within limits

This is the most sophisticated controller in Module 3.

It implements:

- Input validation.
- Unique order ID validation.
- Budget preflight checks.
- Deadline reservation.
- Persistent configuration manifests.
- Worker checkpoints.
- Cumulative quality evaluation.
- Stop decisions.
- Error and cancellation handling.
- Final reporting.

The upstream worker generates five illustrations, publishes a marker, and waits for the notebook’s decision.

```text
Worker                             Controller

Generate pictures 1–5
Write ready-5 ───────────────────► Review pictures
                                   Check budget
                                   Check deadline
                                   Check acceptance
              ◄─────────────────── Write decision-5

Continue or stop
```

The current decision logic checks:

1. Deadline.
2. Budget.
3. Cumulative acceptance rate.
4. Whether the queue is complete.

The bundled recording stopped after five illustrations because three passed the judge.

```text
Acceptance rate       60%
Minimum required      70%
Outcome               acceptance_rate_below_minimum
```

#### Local considerations

The upstream notebook defaults are:

| Setting | Upstream default |
|---|---:|
| Budget | $0.25 |
| Timeout | 10 minutes |
| Minimum acceptance | 70% |
| Checkpoint size | 5 |

These values require reconsideration on the M6.

Using our benchmark, loading SANA and generating 25 images already takes approximately **10.23 minutes**, excluding evaluation.

The original ten-minute limit would therefore expire before the anticipated completion of a cold 25-image run.

I recommend preserving the limit mechanisms and making the local thresholds explicit and configurable.

---

## 4. The critical distinction between jobs and records

This is the most important architectural principle in Module 3.

**A failed job can contain successfully completed records.**

The upstream `collect_batch()` function correctly examines each expected illustration independently of the final job state.

For example:

| Order | Worker state | Artifact | Record outcome |
|---|---|---|---|
| k01 | FAILED | Valid PNG | Completed |
| k02 | FAILED | Valid PNG | Completed |
| k03 | FAILED | Valid PNG | Completed |
| k04 | FAILED | Truncated PNG | Invalid |
| k05 | FAILED | Missing | Pending recovery |

The infrastructure failure does not invalidate k01 through k03.

The local implementation should maintain three separate levels of state.

### Logical job

```text
Job: batch-01
Requested: 25
Completed: 25
Attempts: 2
Final state: COMPLETED
```

### Execution attempts

```text
Attempt 1
    State: FAILED
    Reason: worker_terminated
    Completed: 5

Attempt 2
    State: COMPLETED
    Completed: 20
```

### Individual records

```text
k01–k05     Completed by attempt 1
k06–k25     Completed by attempt 2
```

Recovery must reconcile the artifacts themselves, independently of the job state.

A quality rejection must also remain separate from an infrastructure failure. A valid illustration receiving a judge verdict of `RETRY` is still a completed generation record.

---

## 5. Existing local infrastructure assessment

We already have significant functionality from Module 2.

| Existing component | Reusable capability |
|---|---|
| [local_serverless.py](./02-multi-agent-media-workflows/code/local_serverless.py) | Job submission, status, waiting, cancellation, retrieval |
| [gpu_job_manager.py](./02-multi-agent-media-workflows/code/gpu_job_manager.py) | Serialized inference, queue, progress and execution metrics |
| [sana-server.py](./02-multi-agent-media-workflows/code/sana-server.py) | SANA loading, inference, cancellation and MPS synchronization |
| [local_agent_utils.py](./02-multi-agent-media-workflows/code/local_agent_utils.py) | Local Ollama and structured vision judging |
| [local_memory.py](./02-multi-agent-media-workflows/code/local_memory.py) | Exclusive model access and memory coordination |
| [local_config.py](./02-multi-agent-media-workflows/code/local_config.py) | Centralized models and service configuration |
| [local-services.py](./02-multi-agent-media-workflows/code/local-services.py) | Managed local service lifecycle |
| [wan-mps-server.py](./02-multi-agent-media-workflows/code/wan-mps-server.py) | Optional local video support |
| [test_local_jobs.py](./02-multi-agent-media-workflows/code/test_local_jobs.py) | Existing testing framework |

There is no reason to introduce another inference framework.

### Existing limitations

#### A. The job queue is volatile

`GPUJobManager` currently uses an in-memory collection and `deque`.

If the server process terminates, its job state disappears.

#### B. Artifacts are temporary

The existing GPU job manager creates a `TemporaryDirectory` for each job.

Results are exposed through the successful-job interface. This does not adequately preserve partial output from a terminated batch worker.

#### C. SANA batches are limited to four prompts

The existing `ImageBatch` model defines:

```python
prompts: list[str] = Field(min_length=1, max_length=4)
```

This is appropriate for Module 2.

Simply increasing that limit to 200 would leave the persistence and recovery problems unresolved.

#### D. Managed mode unloads SANA

This is the most consequential finding.

`local-services.py` enables:

```python
LOCAL_MANAGED_DIFFUSION="1"
```

The existing job manager releases the model at the end of a managed inference stage.

That behavior supports the memory coordination required by Module 2, where agents, vision models and diffusion models alternate.

For Module 3, we need a generation session that holds the existing diffusion memory lease across multiple logical jobs and releases it when generation finishes or evaluation begins.

I recommend making this an explicit batch execution mode while preserving the existing Module 2 behavior.

---

## 6. SANA benchmark verification

I checked the existing model configuration, SANA server, and SANA test script.

| Parameter | `module3.md` | Existing implementation | Result |
|---|---|---|---|
| Model | Sana 1600M 1024px | Sana 1600M 1024px | Match |
| Resolution | 1024 × 1024 | 1024 × 1024 test and request default | Match |
| Inference steps | 20 | 20 | Match |
| Guidance scale | 4.5 | 4.5 | Match |
| Device | MPS | MPS | Match |
| Precision | float16 | float16 | Match |
| Cached models | Preferred | `local_files_only=True` | Match |
| Seed handling | Reproducible | CPU generator with explicit seed | Supported |

Selected model:

```text
Efficient-Large-Model/Sana_1600M_1024px_diffusers
```

**The existing SANA configuration is suitable for Module 3.**

I verified the configuration statically. I did not rerun the performance benchmark.

### Resolution incompatibility

Upstream `batch_jobs.py` defines:

```python
IMAGE_SIZE = (512, 512)
```

The quality evaluator checks against this value.

Our valid 1024 × 1024 illustrations would consequently receive an `INVALID` verdict.

The expected resolution must come from the selected generation configuration, retaining the original 512 × 512 expectation for the cloud worker.

### Seed handling

The current SANA batch server derives individual seeds using:

```python
seed = batch.seed + i
```

That creates a potential recovery issue when a replacement job contains only the missing records. Their positions may change.

Each order should receive a stable seed before partitioning, and that seed should be persisted in the run manifest.

---

## 7. Homework dataset discrepancy

The [homework instructions](./cohorts/2026/homework/03-batch-media-generation-at-scale/homework.md) specify:

```text
examples/mediafactory/data/kids.csv
```

The lessons use:

```text
01-consistent-media-generation-on-serverless-gpus/assets/kids.csv
```

I compared both files programmatically.

| Comparison | Result |
|---|---:|
| Homework records | 200 |
| Prepared Module 1 records | 200 |
| Matching IDs | 200 |
| Matching names | 200 |
| Matching ages | 114 |
| Matching wishlists | 24 |
| Exact matches across original fields | 24 |
| Prepared rows with complete text fields | 200 |

For example:

| Field | Homework k25 | Prepared Module 1 k25 |
|---|---|---|
| Name | Will | Will |
| Age | 17 | 11 |
| Wishlist | Books | a stack of storybooks |

The prepared file also contains the required additional columns:

```text
wish
greeting
prompt
```

### Recommendation

- Use the prepared Module 1 dataset for the original four lessons.
- Prepare a separate enriched homework CSV from the original 200-order dataset.
- Preserve the original IDs, names, ages and wishlists.
- Validate all generated fields through the Module 1 input models.
- Retain the enriched CSV as a reproducible run input.

The existing prepared file should not be copied wholesale into the homework workflow.

---

## 8. Proposed local architecture

```text
┌────────────────────────────────────────────────┐
│              Module 3 notebooks                │
│          3.1     3.2     3.3     3.4          │
└───────────────────────┬────────────────────────┘
                        │
                Batch interface
                        │
            ┌───────────┴───────────┐
            │                       │
      Nebius backend           Local backend
       Existing CLI                 │
       Existing S3          Persistent job queue
                                    │
                           Job/attempt controller
                                    │
                         Single inference worker
                                    │
                            SANA · MPS · FP16
                                    │
                       Atomic artifact publication
                                    │
                         Local filesystem storage
                                    │
                         Deterministic reconciliation
                                    │
                      Local Ollama quality evaluation
                                    │
                         Metrics and summary.json
```

### Design principles

- One GPU-intensive inference worker.
- Multiple queued logical jobs.
- A persistent queue independent of the notebook kernel.
- A model lifetime independent of logical job boundaries.
- Reuse of the existing SANA loading and inference functions.
- Reuse of existing memory coordination.
- Separate generation and quality evaluation phases.
- No Docker, S3 or cloud service requirement.
- No LLM involvement in recovery decisions.

### Worker process

I recommend a dedicated local batch worker process using the existing SANA implementation.

The controller remains alive independently of that worker.

This permits testing actual process termination while preserving the controller, queue and completed artifacts.

The inference implementation should be shared with the existing service to avoid maintaining two copies of the SANA pipeline.

---

## 9. Persistent storage design

I recommend starting with filesystem-backed JSON, consistent with the upstream persistence approach.

### Proposed directory structure

```text
03-batch-media-generation-at-scale/
└── code/
    └── runs/
        └── local/
            └── homework3-<run-id>/
                ├── manifest.json
                ├── orders.csv
                ├── queue.json
                ├── events.jsonl
                ├── summary.json
                │
                ├── jobs/
                │   ├── batch-01/
                │   │   ├── job.json
                │   │   ├── shard.csv
                │   │   └── attempts/
                │   │       ├── 001.json
                │   │       └── 002.json
                │   └── batch-02/
                │
                ├── cards/
                │   ├── k01/
                │   │   ├── card.json
                │   │   ├── illustration.png
                │   │   └── generation.json
                │   └── k02/
                │
                ├── reviews/
                │   ├── k01/
                │   └── k02/
                │
                └── checkpoints/
                    ├── before-resume.json
                    └── recovery-report.json
```

An exclusive controller lock and atomic file replacement would protect queue and job updates.

### Why JSON initially

For 200 orders, a single inference worker, and a single controlling scheduler, this workload is manageable with filesystem persistence.

Advantages include:

- Compatibility with upstream JSON reports.
- Easy inspection and debugging.
- Straightforward backup.
- No additional dependencies.
- Simple recovery tests.
- Human-readable execution evidence.

SQLite remains an option if concurrent controllers or more complex transactional requirements emerge.

---

## 10. Checkpointing and artifact identity

Checking whether `illustration.png` exists is insufficient.

Each illustration should have a persistent generation identity calculated from its effective inputs.

### Proposed identity inputs

```text
Order ID
Prompt
Negative prompt
Seed
Model identifier and revision
Width
Height
Inference steps
Guidance scale
Precision
Generation configuration version
```

A SHA-256 digest of the canonical configuration identifies the requested generation.

A separate SHA-256 digest identifies the actual PNG contents.

### Atomic publication

```text
1. Generate illustration.
2. Write temporary PNG.
3. Verify its format, dimensions and complete decoding.
4. Calculate SHA-256.
5. Publish the PNG using atomic rename.
6. Persist generation metadata and timing.
7. Mark the record complete.
```

The worker should also persist its intended record and configuration before inference. Recovery can then reconcile a valid published PNG if the process dies between publication and metadata completion.

### Recovery decisions

| Condition | Action |
|---|---|
| Valid PNG and matching generation identity | Skip |
| Missing PNG | Generate |
| Truncated PNG | Regenerate |
| Incorrect dimensions | Regenerate |
| Modified image hash | Investigate and regenerate if invalidated |
| Changed prompt | Generate new version |
| Changed seed | Generate new version |
| Changed model or inference settings | Generate new version |
| Missing final job metrics but valid records | Reconstruct metrics |
| Previous attempt interrupted | Preserve completed records |
| Retry limit exhausted | Record terminal failure |

Recovery would be deterministic and testable with a mock generator.

---

## 11. Spot preemption emulation

I recommend implementing two separate tests.

### Test A — Graceful cancellation

Exercise the existing cancellation pathway.

```text
Submit job
Generate several illustrations
Request cancellation
Worker acknowledges cancellation
Persist job state
Reconcile outputs
Resume missing records
```

### Test B — Actual worker termination

This is the primary recovery acceptance test.

```text
Submit 25 illustrations
          │
Complete five illustrations
          │
Save SHA-256 fingerprints
          │
Terminate the dedicated worker process
          │
Detect lost worker
          │
Mark execution attempt interrupted
          │
Reconcile all 25 records
          │
Restart inference worker
          │
Generate outstanding records only
          │
Verify original fingerprints
          │
Publish recovery report
```

The test should include termination during an active generation as well as at a completed-record boundary.

### Expected acceptance criteria

These are proposed test targets, not measured results.

| Metric | Target |
|---|---:|
| Requested illustrations | 25 |
| Completed before interruption | 5 |
| Remaining illustrations | 20 |
| Final completed illustrations | 25 |
| Execution attempts | 2 |
| Previously completed illustrations redrawn | 0 |
| Original fingerprints unchanged | 100% |
| Peak inference concurrency | 1 |
| Recovery time | Measured |
| Model reload time | Measured |
| Interrupted inference time | Measured |

I recommend a configurable maximum of two retries per failed record initially.

Failures caused by cancellation, worker termination, model loading, invalid inputs and inference errors should remain distinguishable in the reports.

---

## 12. Quality evaluation

The upstream implementation already uses Pydantic AI effectively.

Its `Review` schema contains:

```python
verdict: Literal["PASS", "RETRY"]
problems: list[str]
fix: str
```

A validator requires a rejected illustration to have identified problems and a suggested correction.

The upstream evaluator also accommodates missing, invalid and unparseable reviews.

Its cache identity includes:

- Image contents.
- Review brief.
- Vision model.
- Judge instructions.

This is worth preserving.

### Local judge

The existing Module 2 configuration provides:

| Component | Existing default |
|---|---|
| LLM | `gpt-oss:20b` |
| Vision judge | `qwen3-vl:4b` |
| Provider | Local Ollama |
| Framework | Pydantic AI |
| Structured output | `NativeOutput` |

The local implementation can reuse `image_judge_for()` with the upstream `Review` schema and the homework-specific brief.

The review cache must incorporate the actual local judge identity and settings.

### Memory management

For the main production run, I recommend:

```text
Phase A — Generation
    Release Ollama models
    Acquire diffusion memory lease
    Load SANA
    Generate queued illustrations
    Persist all checkpoints
    Unload SANA

Phase B — Evaluation
    Release diffusion memory lease
    Load vision judge
    Evaluate completed illustrations
    Persist review results
    Produce summary
```

For Lesson 3.4, checkpoint-based quality control remains necessary. We should support alternating generation and evaluation at configured checkpoints, measuring any reload overhead.

A fully deferred evaluation run cannot claim to enforce an acceptance threshold during generation.

---

## 13. Local cost accounting

Using the verified benchmark assumptions:

```text
Model loading         207.21 seconds
Warm generation        16.27 seconds/image
Allocated compute       $0.97/hour
```

### Projected generation costs

| Workload | Model loads | Estimated time | Allocated cost |
|---|---:|---:|---:|
| 1 image, cold | 1 | 3.72 min | $0.06 |
| 5 images | 1 | 4.81 min | $0.08 |
| 25 images | 1 | 10.23 min | $0.17 |
| 25 images, one restart | 2 | 13.69 min | $0.22 |
| 200 images | 1 | 57.69 min | $0.93 |
| 200 images, one restart | 2 | 61.14 min | $0.99 |
| 200 images, eight cold batches | 8 | 81.86 min | $1.32 |
| 200 images, 200 cold jobs | 200 | 12.42 hours | $12.04 |

These are estimates derived from the supplied benchmark. They exclude evaluation, additional interrupted work, storage overhead and controller delays.

### Model residency impact

For the full 200-image workload:

| Execution strategy | Estimated time |
|---|---:|
| One persistent model load | 57.69 min |
| Reload every 25 images | 81.86 min |
| Reload for every image | 744.93 min |

Keeping the model warm saves approximately **11.45 hours** compared with loading it independently for every image.

### Accounting method

I recommend reporting two distinct time measures.

**Elapsed wall time**

```text
Final outcome timestamp − first submission timestamp
```

Includes all queueing, interruptions, recovery and review delays.

**Allocated local compute cost**

```text
$0.97 × total allocated execution seconds / 3600
```

Include measured loading, inference, interrupted execution, recovery work and evaluation without double-counting overlapping intervals.

Track idle waiting separately and explicitly document the allocation basis.

The original upstream calculation sums job creation-to-finish durations. Applying that formula directly to multiple queued local jobs would incorrectly charge for overlapping queue wait time.

---

## 14. Homework metrics

The [Homework 3 specification](./cohorts/2026/homework/03-batch-media-generation-at-scale/homework.md) requires a single summary for the entire run.

We should preserve its fields and provide additional local evidence.

| Required field | Local interpretation |
|---|---|
| `records` | Original number of orders |
| `completed_records` | Distinct orders with valid illustrations |
| `outcome` | Completion or explicit stop reason |
| `job_ids` | Local job identifiers, including recovery attempts as documented |
| `peak_parallel_jobs` | Peak simultaneously executing local jobs |
| `actual_wall_min` | First submission through final outcome |
| `total_cost_usd` | Allocated local compute cost |
| `accepted_illustrations` | Distinct judge passes |
| `reviewed_illustrations` | Distinct completed reviews |
| `completed_before_interruption` | Verified original IDs |
| `generated_on_resume` | Actual replacement worker generation IDs |
| `regenerated_count` | Intersection of original and resumed generation IDs |

Additional local metrics should include:

```text
execution_backend
hardware
model_id
model_load_seconds
active_inference_seconds
interrupted_execution_seconds
recovery_seconds
evaluation_seconds
queue_wait_seconds
logical_jobs
execution_attempts
worker_restarts
retry_count
skipped_existing
invalid_artifacts
peak_executing_jobs
allocated_hourly_rate_usd
cost_per_accepted_illustration
```

For the proposed production configuration:

- Eight logical batches of 25 orders.
- One executing inference worker.
- One intentional worker interruption.
- Recovery of outstanding records.
- One consolidated report.

These are proposed settings. Actual run results must come from measured execution.

The homework explicitly asks for Nebius Spot statistics. Our report must clearly identify local equivalents and disclose that no Nebius Spot jobs were executed.

---

## 15. Proposed implementation files

I recommend keeping most new functionality within Module 3.

### New files

| Proposed file | Purpose |
|---|---|
| `local_batch.py` | Local equivalent of `SpotBatch`, submission and lifecycle |
| `local_batch_worker.py` | Persistent inference worker using existing SANA functions |
| `local_batch_store.py` | Durable manifests, artifact validation and reconciliation |
| `local_batch_metrics.py` | Local timing, recovery and allocated cost accounting |
| `test_local_batch.py` | Lightweight lifecycle and recovery tests |

A dedicated homework notebook can follow once the execution layer is validated.

### Existing files requiring targeted changes

| File | Change |
|---|---|
| `batch_jobs.py` | Isolate cloud dependencies and support configurable image validation |
| `spot_resume.py` | Support local job information and recovery evidence |
| `batch_costs.py` | Support local judge identity, storage and cost calculations |
| `module2.py` | Select local or Token Factory judge |
| `run_limits.py` | Local execution and allocation controls |
| Module 3 notebooks | Explicit backend selection and local explanations |
| Module 2 SANA implementation | Share inference functions if necessary |

The original cloud worker scripts should remain intact wherever practical.

The local interface should support the familiar notebook operations:

```python
job_id = batch.submit("batch-01", orders)
```

```python
states = wait_for_jobs(jobs)
```

```python
summary, images = batch.results(groups, jobs, states)
```

Backend-specific implementation details should stay outside the educational notebook cells.

---

## 16. Dependency and validation findings

I checked the existing `ai-studio` environment.

| Component | Status |
|---|---|
| Python | 3.12.16 |
| `nbformat` | Available |
| `pydantic_ai` | Available |
| `dotenv` | Available |
| Pillow | Available |
| `boto3` | Missing |
| `botocore` | Missing |

Both missing packages are cloud-related dependencies imported by the upstream implementation.

I recommend moving those imports behind the Nebius backend selection so the local notebooks can run without installing them.

### Validation completed during Phase 1

| Check | Result |
|---|---|
| Module 3 source inventory | Passed |
| Python syntax parsing, nine modules | Passed |
| Lesson 3.1 notebook structure | Passed |
| Lesson 3.2 notebook structure | Passed |
| Lesson 3.3 notebook structure | Passed |
| Lesson 3.4 notebook structure | Passed |
| Homework dataset IDs | 200 unique |
| Prepared dataset IDs | 200 unique |
| Prepared text field completeness | 200 complete |
| SANA configuration comparison | Passed |
| Full upstream runtime imports | Not verified |
| Live SANA generation | Not executed |

The notebooks passed `nbformat` validation. Their cells have not been executed.

---

## 17. Recommended implementation sequence

| Phase | Deliverable | Acceptance gate |
|---|---|---|
| **1** | Analysis and implementation plan | **Complete** |
| **2** | Local batch interface, persistent worker, filesystem storage | Mock jobs execute serially |
| **3** | Durable checkpoints, retries and reconciliation | Restart and duplicate prevention tests pass |
| **4** | Cancellation and actual worker termination | Recovery proves zero unnecessary redraws |
| **5** | Local vision judge and resumable evaluation | Cached reviews survive restart |
| **6** | Local cost accounting and homework reports | Metrics independently reconcile |
| **7** | Notebook adaptation and validation | Lightweight and approved live tests pass |

### Recommended validation progression

```text
Mock generator — 3 orders
        ↓
Mock generator — 25 orders
        ↓
Mock generator — 200 orders
        ↓
Mock worker termination and recovery
        ↓
Live SANA — 2 or 3 orders, after approval
        ↓
Live SANA — 25-order interruption test
        ↓
Review recovery evidence
        ↓
Full 200-order production run, after approval
```

This sequence allows us to develop and verify nearly all scheduling, recovery, checkpointing and reporting behavior without consuming significant GPU time.

---

## 18. Decisions for approval

My recommended defaults for implementation are:

| Decision | Recommendation |
|---|---|
| Production model | SANA 1600M 1024px |
| Resolution | 1024 × 1024 |
| Steps | 20 |
| Guidance | 4.5 |
| Persistence | Atomic JSON and filesystem |
| Inference concurrency | 1 |
| Logical production batch size | 25 |
| Model lifetime | Persistent across logical batches |
| Retry limit | Two retries per failed record |
| Recovery test | Real dedicated worker termination |
| Judge | Existing Ollama `qwen3-vl:4b` configuration |
| Evaluation | Separate generation and review phases, with checkpoint mode available |
| Compute allocation | $0.97/hour |
| Cloud implementation | Preserve |
| Additional dependencies | None anticipated |

The production budget, deadline, acceptance threshold and homework illustration theme can be selected after lightweight validation and a small approved live sample.

---

## Conclusion

Module 3 is a good fit for our existing local architecture. The upstream course already provides useful mechanisms for job receipts, fingerprinting, recovery evidence, structured evaluation and run limits.

The main engineering work is **making execution durable while keeping SANA resident across logical jobs**.

The expected 200-image generation workload remains approximately **58 minutes and $0.93 in allocated compute**, or approximately **61 minutes and $0.99 with one additional model load**, before evaluation and other overhead.

**Phase 1 is complete. I recommend proceeding with Phase 2 using the architecture above, beginning with the persistent local batch interface and mock generator tests.**

I have stopped at the approval boundary specified in `module3.md`. No repository files have been changed.
