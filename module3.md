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
