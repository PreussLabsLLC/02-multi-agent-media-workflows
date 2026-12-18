# Module 3 on Apple Silicon

Open [the local lessons](code/nb-local-lessons.ipynb) or [the local homework](code/nb-local-homework.ipynb) in the existing **ai-studio** kernel. Start in the notebook's directory. Mock mode runs without an account, cloud libraries, GPU or network. Mock images are solid colors and the default mock judge always passes them.

For real images use the Module 2 environment, the cached SANA 1600M 1024px snapshot, and loopback Ollama with the installed vision model. The local worker imports the Module 2 SANA pipeline directly. No HTTP diffusion server is needed. Keep unmanaged GPU services idle. The worker acquires the Module 2 diffusion lock, which releases resident Ollama models, then loads the pinned snapshot offline. It releases SANA before review. An unavailable Ollama service prevents the memory handoff. Use the existing Module 2 settings for `OLLAMA_URL`, `LOCAL_JUDGE_MODEL`, `HF_HOME`, `HF_HUB_CACHE` and `LOCAL_MEMORY_LOCK`.

## Run the checks

From `03-batch-media-generation-at-scale/code` in ai-studio, run the lightweight tests first.

```bash
python -m unittest -v test_local_batch
```

For a small live test, use two records and one job per record. Reuse the same name for a replay. Use a fresh name for a new measurement.

```python
import asyncio
from local_batch import LocalBatch
from local_batch_store import orders

rows = orders()[:2]
batch = LocalBatch("smoke-01", rows, mock=False, minutes=30, retries=0)
for row in rows:
    batch.submit(row["id"], [row])
print(batch.wait_for_jobs())
print(batch.report()["worker_starts"])
print(asyncio.run(batch.evaluate())["reviewed_illustrations"])
```

Use `await batch.evaluate()` in a notebook. The following optional integration test uses real MPS inference for 25 pictures and deliberately kills only its own worker after five. It has a one-hour deadline and a one-dollar local allocation limit. The test asserts the saved hashes, replacement IDs and attempt counts. Repeating the command with the same ID validates existing results.

```bash
LIVE_M3_RECOVERY=1 M3_RUN_ID=recovery-01 python -m unittest -v test_local_batch.LiveRecoveryTest
```

To verify the judge and its cache independently, reuse a saved run that contains the first two lesson illustrations at the default seed. The test checks their generation receipts in a temporary directory, runs two real reviews, then asserts that replay adds no evaluation time.

```bash
LIVE_M3_JUDGE=1 M3_RUN_ID=smoke-01 python -m unittest -v test_local_batch.LiveReviewTest
```

## How to resume

The controller writes immutable order inputs and a queue to `code/runs/local/<run-id>/`. Submission saves a job. Calling `wait_for_jobs()` starts draining the queue in order. One process serves the whole generation phase. Its process ID, assigned records, actual draws, timings and any failures appear in `queue.json`. An exclusive lock prevents two controllers from running the same queue. The child inherits the lock so a disconnected controller cannot race a final write.

- Reopen with the same name, orders, model, seed and limits. Repeat the submit and wait cells. An identical submission returns the saved label. Changed inputs require a new name.
- Check `batch.status()` or read `queue.json` while running. For a graceful stop use `batch.cancel(label)` from another thread with the existing object. This stops the run at that job and preserves published images. A cancelled run stays stopped. An unexpected worker exit triggers automatic reconciliation and up to two retries per job by default. The time limit counts active generation and review attempts, including failures. Idle time and retry delays appear only in wall time.
- The worker records the input identity and image checksum, then publishes the complete PNG with an atomic rename. A matching receipt, hash, dimensions, PNG end marker and successful decode are required for reuse. Order seeds survive repartitioning. Each attempt writes compatible illustration timings under `attempts/<number>/metrics_batch.json`. Check `worker.log` for load and inference diagnostics.
- The interruption exercise saves `before-resume.json` before killing the child. `generated_on_resume` covers the interrupted shard only. `regenerated_count` counts overlap with the snapshot. `changed_originals` lists hash mismatches. Review `summary.json` alongside the attempt receipts.
- `evaluate()` uses the Module 3 picture brief and structured review schema with concise judging instructions for the Module 2 local judge. The local response cap defaults to 512 tokens or the smaller Module 2 limit. Pass `review_tokens` to `LocalBatch` to override it. The cache key includes the PNG hash, brief, model name, token limit, instructions and schema. A rejected image remains a completed record. An individual review times out after 90 seconds by default. A timeout triggers up to two retries with a 60-second pause before each. Set `review_retry_delay` to change the pause. After retries run out, review continues with the next image. Check `skipped_review_ids` in the report for missing verdicts. Rerun evaluation after a connection error. Set `review_timeout` in seconds for slower models. Saved reviews are reusable.

## Homework and costs

The homework notebook preserves all 200 original orders from `examples/mediafactory/data/kids.csv`. It adds watercolor Christmas prompts, wishes and greetings in `orders.csv`, validates them with Module 1 and writes each `card.json`. Check the generated text and choose an acceptance threshold suited to your brief before a live run. The 50% example is a starting point for a pilot, not a course requirement.

The optional supervised path releases SANA after each 25-order shard and reviews the available images before proceeding. Lesson 3.4 uses five-order shards. Set `SUPERVISED = False` in the homework notebook to keep the worker warm across the entire queue and evaluate afterwards. In that mode the acceptance floor applies only at the end. The homework opens with `LIVE = True` and `SUPERVISED = False`. Set `LIVE = False` for a mock rehearsal.

At 207.21 seconds per load and 16.27 seconds per image, 200 images with one interruption project to about 61 minutes with deferred reviews or 85 minutes with eight supervised shards. Both figures exclude review time. Measure the judge separately before choosing limits. The deadline, budget and acceptance floor are independent stop conditions.

The local allocation is $0.97 per hour. The report charges each worker attempt and each evaluation interval once, including startup, memory handoff, failed work and retries. Queue waits for logical jobs are reported separately and never summed into the charge. Recovery overhead includes the replacement startup, already counted in attempt time. Elapsed wall time runs from first submission through the last recorded outcome, including waits. An interrupted controller can leave only a lower bound for the final attempt duration. The local peak counts executing workers. Label all results as local when discussing [the homework](../cohorts/2026/homework/03-batch-media-generation-at-scale/homework.md). No cloud Spot job statistics or token fees are inferred.
