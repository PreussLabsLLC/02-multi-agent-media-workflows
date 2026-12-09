# Homework 2 on Apple M6 compared with Nebius

The M6 executed both notebooks’ tool paths under a loopback-only network policy. The final checks produced four SANA keyframes and one WAN clip from the judge-approved telescope fixture. Qwen3-VL matched all 15 full-brief fixture references. The corrected one-batch replay saved two reviews and made no clip.

The local notebooks keep the course’s 832×480 keyframes, seed 7, four-prompt limit, judge instructions, `Review` fields and validation, three labeled fixtures, and approval gate. Q1–Q3 use Leo’s birthday idea. Q4 removes the text and logo restrictions for one trial per image. Q5 restores the full brief for five trials per image. The batch uses seed 7 for the first image and increments the seed for each subsequent image. Q6 uses the recorded first batch with a one-batch limit. [Homework 2](https://github.com/DataTalksClub/production-ai-agents-for-media-generation/blob/main/cohorts/2026/homework/02-multi-agent-media-workflows/homework.md) · [Course judge notebook](https://github.com/DataTalksClub/production-ai-agents-for-media-generation/blob/main/02-multi-agent-media-workflows/code/04-judge-loop.ipynb)

| Stage | Original coursework | Local M6 |
| --- | --- | --- |
| Agent | Token Factory model with lesson fallbacks | Ollama GPT-OSS 20B produces the prompts and tool calls |
| Judge | Token Factory vision model from lesson 2.2 | Ollama Qwen3-VL 4B returns JSON constrained by the original `Review` schema and validated by Pydantic AI |
| Endpoint | Starts and stops a remote GPU deployment | A virtual handle probes a loopback service. SANA loads upon the image request and unloads before the tool returns |
| Batch Job | Spot H100 runs a container and stores output in object storage | A local FIFO worker runs SANA once per batch and serves artifacts over loopback HTTP |
| Review replay | Recorded keyframes and recorded clip | Same fixtures and batch rules. The local agent and judge determine the result of each replay |
| Live video | WAN Job on a remote GPU, separately from the replay | WAN 2.2 TI2V 5B on MPS with a configurable frame count, size, and inference steps |
| Cost | Spot H100 price of $2.07/hour in the assignment | Estimated $0.97/hour of active local service time, including model loading and cleanup. Full timing stays with the artifacts |

Tool calls and fixture scores are observations from a particular run. Different checkpoints, backends, and model decisions can change these values. An invalid judge response is an error. A valid but inaccurate PASS can allow a clip. The video gate checks the saved review verdict and the keyframe’s membership in the current card.

## LTX-2.3 MLX Q4 investigation

The `dgrauet/ltx-2-mlx` port documents frame-zero image conditioning with a Q4 LTX-2.3 model pack. The upstream README lists the Q4 pack at about 12 GB and advertises a 16 GB memory floor. Treat those figures as upstream estimates. The text encoder, runtime buffers, and video or audio decoding also affect peak unified memory. [MLX port and CLI](https://github.com/dgrauet/ltx-2-mlx) · [Q4 checkpoint](https://huggingface.co/dgrauet/ltx-2.3-mlx-q4)

An optional experiment would stage the Q4 pack and its dependencies in a separate MLX environment and run the distilled image-to-video CLI against the approved telescope fixture. Run it alone with external network access blocked, then measure peak memory and confirm the output decodes before integrating it into the managed video service. An example command to test after staging the local pack and MLX dependencies is:

```bash
HF_HUB_OFFLINE=1 ltx-2-mlx generate --distilled --low-ram \
  --model /path/to/ltx-2.3-mlx-q4 --width 512 --height 320 \
  -f 9 --frame-rate 24 --seed 7 --image ../assets/judge-fixtures/02-first-image.png 0 1.0 \
  --prompt "Snow falls gently around the telescope" --output ltx-probe.mp4
```

The investigation used upstream documentation. The LTX weights and runner were not installed for this task, and the example has not been benchmarked on the M6.

## M6 verification

The Dec 8 validation ran Ollama 0.40.13 and both diffusion workers under a loopback-only macOS process policy. The client verified that an external TCP socket was denied. The model weights came from the existing local caches. The smoke tests ran the notebooks’ actual Python cells in stages, including a rerun after the batch service restart. Jupyter rendering was outside the smoke test.

| Check | Observed result |
| --- | --- |
| Notebook schema and code cells | Both notebooks validated. The full brief, schema, judge prompt, and fixture references matched the course notebook |
| Job compatibility | Controlled HTTP test passed for polling, queued and busy states, cancellation, generation errors, result downloads, and both Endpoint and Job interfaces |
| Shared memory lease | Controlled test passed. SANA and WAN waited while the Ollama lease was held. Each stage unloaded Ollama before loading diffusion and unloaded its diffusion model before the next stage acquired the lease |
| Q1 Endpoint | GPT-OSS called start, generate, and stop. The trace had four tool-call events, including an initial retry for the model name’s capitalization. Real SANA returned a PNG at 832×480. This diagnostic used four inference steps and the cold pipeline load took about four minutes |
| Q2/Q3 batch | The six-prompt call was rejected and GPT-OSS retried with four prompts. A restart interrupted the first submitted Job. The rerun submitted one Job and produced four valid 832×480 PNGs using 20 steps. Active service time was 300.79 s, including 271.07 s of loading and 29.45 s of generation. At $0.97/hour, the estimate was $0.0810 total or $0.0203 per image. [Batch metrics](out/jobs/images-20261208-222658-878692/metrics.json) |
| Q4 shortened brief | Two PASS verdicts in three valid responses. Qwen3-VL rejected the child fixture and passed the telescope and signature fixtures |
| Q5 full brief | 15 of 15 verdicts matched. The telescope passed 5/5, the child was rejected 5/5, and the signature was rejected 5/5. All 15 responses validated with the original Review schema |
| Approval gate | The notebook test refused an unreviewed option, a RETRY, a keyframe from another batch, and a second clip. It accepted the test card’s reviewed PASS |
| Live batch review | The judge rejected the first generated bicycle for a missing bow. A second candidate exceeded the model’s output limit. The judge now has an explicit configurable token budget, which was exercised in the final fixture check and Q6. An evaluation error leaves the keyframe unapproved. The bicycle images were not used for the WAN verification |
| Q6 one-batch replay | The initial run stopped after GPT-OSS repeatedly supplied an unsupported `timeout` argument. The tool instructions now name the allowed fields and allow more validation retries. The corrected replay saved two RETRY reviews. GPT-OSS attempted a revised batch, the one-batch limit refused it, and there was no clip |
| Real WAN video | The gate refused a rejected fixture without submitting a WAN Job. WAN then animated `02-first-image.png`, which the judge had approved five times. The `short` profile produced a decodable 512×288 H.264 clip with 17 frames at 16 FPS. The Job took 543.04 s active, including 494.2 s to load the model, for an estimated $0.1463. The driver reported 22.01 GiB during denoising. Frames were distinct and Ollama resumed with a valid PASS for the fixture. [Clip](out/jobs/video-20261208-225204-652071/video.mp4) · [Video metrics](out/jobs/video-20261208-225204-652071/metrics.json) |

The temporary services shut down after verification. Python’s resource tracker reported one semaphore to clean up per diffusion process at shutdown. The downloaded artifacts decoded successfully.

## Earlier notebook and LAN integration history

This section records the prior split Mac/RTX setup. Use the [current M6 setup](README.md) for the local workflow.

The local Endpoint is a notebook handle for a persistent inference server. Stop and delete update that handle. The server keeps its model available for subsequent requests. Each server has its own FIFO Job queue and one GPU execution slot shared by asynchronous Jobs, legacy synchronous inference, model loading and unloading. The scheduler runs GPU Jobs on a background thread. The synchronous routes run in FastAPI’s thread pool. Health and status can respond while either path is using the GPU.

SANA saves real PNGs and passes the requested width and height to Diffusers. For dimensions divisible by 32, it uses the exact inference resolution. WAN keeps the original multipart `/v1/videos/sync` API and the server’s TI2V parameter mapping. For Jobs the notebook sends the selected keyframe as Base64 JSON and downloads the MP4 over HTTP. The notebook writes the original frame bytes, request and metrics beside the video. A completed artifact is available until its server Job is deleted or the process exits.

### Compatibility

- The course pins the `nebius-serverless` 0.2.1 package. Its Endpoint calls use `name`, `image`, `port`, hardware settings, `create/start/stop/wait/delete`, and `id/status/url/token`. Local Endpoint accepts the cloud constructor keywords for the lesson and uses local server URLs. `wait` supports the course’s readiness probe and `until="stopped"`. The older servers’ health fallback establishes liveness only.
- The original Job cell passed `image`, `command`, `gpu`, `pricing`, `timeout`, `disk`, `volumes` and `inject_files`. It used `create/wait/get(quiet=True)/cancel`, `id/status` and `record["status"].get("state_details")`. The local constructor takes `name/model/request/timeout` and optional `keyframe`. Local resource methods return the handle for chaining. The SDK’s polling methods return records, which the local client exposes as `job.record`. The follow-on `04-judge-loop.ipynb` replays prepared results through its judge tools, so its source is unchanged.
- Nebius’s official Job definitions confirm `metadata`, `status.state`, `state_details`, `started_at`, `finished_at`, the lifecycle enum, the list `items` field and cancellation by ID. Its Create, Cancel and Delete RPCs return an Operation. The OpenAPI reference confirms GET and POST on `/ai/v1/jobs`, GET and DELETE on `/ai/v1/jobs/{id}`, and POST on `/ai/v1/jobs/cancel`. The local API uses those paths with inline records and adds result and artifact routes. There is no project scoping, container pull stage or spot retry. [API reference](https://api.nebius.cloud/openapi) · [JobService proto](https://raw.githubusercontent.com/nebius/api/main/nebius/ai/v1/job_service.proto) · [Go SDK](https://pkg.go.dev/github.com/nebius/gosdk%40v0.2.90/proto/nebius/ai/v1) · [Cookbook](https://github.com/nebius/serverless-ai-cookbook)
- `PROVISIONING` means queued, `STARTING` covers preparation and loading, `RUNNING` means inference and output handling, and `DELETING` covers artifact removal. `busy` is independent. `/health` reports process liveness and `/status` reports model readiness and the GPU slot. `GET /v1/models` loads a cold model for Endpoint readiness. `POST /model/unload` releases the cached model when the slot is available.
- The 10-second poll and one-hour wait limit are client-side. The existing cloud wrapper also distinguishes its wait timeout from the remote runtime limit. This local server has no hard runtime limit. Queued cancellations are immediate. Active cancellation stays `CANCELLING` until execution exits, with checkpoints between SANA images and at the end of supported Diffusers inference steps. Loading and encoding may take time to finish. The client never retries submission automatically after a transport failure. Use the server Job list to inspect ambiguous submissions.

### Timing and cost

`metrics.json` contains `queue_s`, `loading_s`, `latency_s`, `generation_s`, `active_s` and `total_s`. Latency entries describe completed generations. Active duration includes preparation, inference and output writes, including work spent before a failure. The notebook calls `add_cost()` and `print_costs(local=True)` using active service time at $0.97/hour. Endpoint handle time, readiness probes, queue time and agent reasoning are excluded. Synchronous SANA image requests carry their own timing fields. The ledger estimates hardware allocation and does not represent a bill.

### Prior LAN setup and API checks

Use the existing Mac startup environment and run `sana-server.py` with `gpu_job_manager.py` beside it. On Windows place `wan-server/wan-server.py` and `gpu_job_manager.py` together in `D:\AI-Studio` and use the existing `wan-start.cmd` with the `ai-studio` environment. Run each service as one process. The notebook defaults to `m6.lan:8001` and `z890.lan:8002`. The existing `IMAGE_ENDPOINT`, `VIDEO_ENDPOINT` and `LOCAL_LLM_URL` settings override the service addresses. Docker, a bucket and cloud credentials are unnecessary.

On the Mac, run `./sana-server.sh` in Terminal and leave that window open while using the notebook. The server logs appear in that terminal. Press Ctrl-C to stop it, or run `./sana-server.sh status` in another terminal to inspect it. Set `SANA_PYTHON` or `SANA_HF_HOME` before starting if your environment or cache lives elsewhere.

```bash
python -m unittest -v test_local_jobs.py

# With the Mac server cache and MPS variables already set:
LIVE_SANA=1 python -m unittest -v test_local_jobs.LiveSanaTest

sana=http://m6.lan:8001
wan=http://z890.lan:8002
curl -fsS "$sana/health"
curl -fsS "$sana/status"
curl -fsS -H 'Content-Type: application/json' -d \
  '{"name":"example","request":{"kind":"images","prompts":["A telescope in snow"],"width":832,"height":480}}' \
  "$sana/ai/v1/jobs"

# Replace JOB_ID with the submitted ID. Poll until COMPLETED to retrieve artifacts.
curl -fsS "$sana/ai/v1/jobs"
curl -fsS "$sana/ai/v1/jobs/JOB_ID"
curl -fsS "$sana/ai/v1/jobs/JOB_ID/result"
curl -fsS "$sana/ai/v1/jobs/JOB_ID/artifacts/image-0.png" -o keyframe.png

python -c 'import base64,json,pathlib; print(json.dumps({"name":"video-example","request":{"kind":"video","prompt":"Snow falls softly","size":"512x288","num_frames":17,"image_b64":base64.b64encode(pathlib.Path("keyframe.png").read_bytes()).decode()}}))' |
  curl -fsS -H 'Content-Type: application/json' --data-binary @- "$wan/ai/v1/jobs"
curl -fsS "$wan/ai/v1/jobs/VIDEO_ID"
curl -fsS "$wan/ai/v1/jobs/VIDEO_ID/artifacts/video.mp4" -o video.mp4

# Cancel outstanding work or remove a finished Job.
curl -fsS -H 'Content-Type: application/json' -d '{"id":"JOB_ID"}' "$sana/ai/v1/jobs/cancel"
curl -fsS -X DELETE "$sana/ai/v1/jobs/JOB_ID"
```

The registry and temporary artifacts are process-local. Download results before stopping the service. If a pipeline stalls inside a GPU operation, cancellation needs that operation to return or an operator to stop the process.

### Prior verification

- The loopback integration test drove both FastAPI apps and the Python Job client with controlled inference backends. It exercised liveness during load, inference and unload, immediate submission, queueing, busy rejections, completion and execution failure, cancellation, recovery, warm reuse, four PNGs, result downloads, deletion, independent server slots, and both legacy inference APIs. A Pydantic AI function model called the actual notebook image and video tools in sequence.
- The WAN multipart OpenAPI schema matches the deployed Windows server for the synchronous route. A live request uploaded an existing SANA frame and returned an H.264 clip at 512×288, 17 frames and 16 fps. After the Windows deployment, a live CUDA Job accepted the SANA keyframe directly over HTTP, moved through STARTING, RUNNING and COMPLETED, and returned a decodable 512×288 H.264 clip with 17 frames at 16 fps. Health and status remained responsive during loading and inference. The server reported 16.44 seconds of model loading and 4.17 seconds of generation. Curl reached the service from this session. The notebook Python client received a LAN connection error before submission, so the combined live notebook workflow remains unverified from this session.
- The lesson notebook passed schema and code-cell compilation checks.
- The isolated Mac MPS test produced four valid 832×480 PNGs with a two-step smoke-test configuration. Both health and status responded during loading and inference. Cold model loading took 177.3 seconds, generation took 8.9 seconds across four images, and a subsequent Job reported zero model-loading time. An earlier run reached its 180-second test deadline while still loading, so the opt-in test now allows up to ten minutes.
- The live Ollama `gpt-oss:20b` agent also called both notebook tools successfully in sequence. That run used real HTTP scheduling and downloads with controlled inference backends. It completed in 228 seconds, including model startup and reasoning.
- The notebook's later SANA 404 was traced to the older synchronous-only process on port 8001. The updated server uses the same port, and the notebook Job client received HTTP 202 and downloaded four valid 832×480 PNGs. The foreground SANA process was left running with its model loaded. If `/health` succeeds while `/ai/v1/jobs` returns 404, check which version owns port 8001 before changing the notebook.
