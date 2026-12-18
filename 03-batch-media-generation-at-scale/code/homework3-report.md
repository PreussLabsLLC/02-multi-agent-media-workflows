# Homework 3 — Running the card factory locally

@DataTalksClub @Nebius adaptation to local generation on 32 GB Mac Mini M6.

Our Apple Silicon run `factory01-sana-deferred` generated **200 of 200 illustrations** and recovered from a simulated Nebius Spot interruption without redrawing a saved image. Review reached **133 of 200** before the three-hour active-time limit stopped the run with `job_timeout`. The [latest summary.json](summary.json) is a snapshot of the live run from December 18, 2026.

## What we changed

We kept the 200 original orders from `kids.csv`, added Christmas watercolor prompts, wishes and greetings, and validated the card inputs with Module 1. We added [local lessons](nb-local-lessons.ipynb) and a [homework notebook](nb-local-homework.ipynb) with mock and live paths. Mock runs let us test the queue and recovery without loading models. All measurements below come from live inference.

We replaced cloud job submission and storage with a [local controller](local_batch.py) and [filesystem checkpoints](local_batch_store.py). Eight jobs of 25 orders ran sequentially. The controller saved inputs, queue state, attempt timings and per-card receipts under `runs/local/factory01-sana-deferred/`. A lock prevented competing controllers from writing to the same queue.

## Sharing memory between model runners

- **Generation.** The [worker](local_batch_worker.py) imported Module 2’s SANA pipeline directly from the offline Hugging Face cache. We ran `Efficient-Large-Model/Sana_1600M_1024px_diffusers` at revision `ac0da2ff55fbe434795be0dce883042e4d49e2fc` on PyTorch MPS in float16, with 1024 × 1024 output, 20 steps, guidance 4.5 and base seed 7. Each order kept its seed across retries.
- **Review.** Ollama served `qwen3-vl:4b` through its OpenAI-compatible endpoint, defaulting to `http://127.0.0.1:11434/v1`. The judge received the image and brief and returned a structured verdict. We capped responses at 512 tokens and cached verdicts by image hash, brief, model and review settings.
- **Memory and startup.** Ollama needed to be reachable so Module 2’s diffusion lock could unload resident models before SANA started. We kept one worker warm across jobs and released SANA before loading the vision judge. The two SANA loads together took 385 seconds. Deferring review avoided a reload after every batch, but delayed the 50% acceptance check until after generation.

## Emulating Nebius preemption and handling timeouts

We tested loss of a worker by deliberately killing the generation process after it saved `k01` through `k05`. The notebook used `interrupt_after=5` to make the interruption repeatable. The controller verified the saved PNGs against their receipts and SHA-256 hashes. The replacement drew only `k06` through `k25` in the first job, then continued the queue. Recovery took 180.6 seconds. All five original hashes matched, with zero duplicate renders across nine attempts for eight jobs.

Timeouts tested a second failure mode during evaluation. An early review of `k39` consumed 900 seconds. We shortened the per-attempt timeout to 90 seconds, saved failures and allowed two retries with a 60-second pause before each. Once retries ran out, the controller skipped that image and continued. We also changed the deadline to count active work, including failed attempts, while excluding notebook downtime and retry pauses. Cached verdicts survived restarts.

The run recorded **25 review timeouts** and two exhausted reviews, `k39` and `k75`. The overall 180-minute deadline ultimately stopped evaluation. The forced worker exit emulated Spot preemption. The deadline was a local stop condition. No Nebius instance was provisioned.

## Results and next run

| Measure | Live result |
| --- | ---: |
| Image inference | 54.2 min, 16.25 s per image |
| Evaluation including failed attempts | 119.1 min |
| Active time / elapsed wall time | 180.0 / 648.6 min |
| Accepted / reviewed | 55 / 133 (41.35%) |
| Images without a verdict | 67 |
| Local allocation at $0.97/hour | $2.91 of $3.00 |
| Local cost per accepted image so far | $0.0529 |

Review consumed about two-thirds of active time. The observed pass rate fell below the 50% target, and 67 images still lack verdicts. We cannot infer a final acceptance rate for all 200. For the next run, we would time a representative review sample and inspect rejections before setting the full budget. At the observed 53.7 seconds per verdict, the remaining reviews alone would need roughly 60 more active minutes and $0.97 in local allocation.

## Reproducing the workflow

Follow the [local setup](../LOCAL.md) in the `ai-studio` environment. From this directory, run `python -m unittest -v test_local_batch`. Start Ollama with the vision model installed and ensure the pinned SANA snapshot is cached. Open the homework notebook with `LIVE = True` and `SUPERVISED = False`. Choose a fresh run name for a new measurement. Reusing the original name and settings reopens its saved state, including the consumed time budget.

The linked JSON preserves the original relative image paths. Resolve them from `runs/local/factory01-sana-deferred/` in the local workspace.
