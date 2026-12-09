# Homework 2 on the M6

Run [03-gpu-tools.ipynb](03-gpu-tools.ipynb) for the Endpoint, batch Job, and cost questions. Run [04-judge-loop.ipynb](04-judge-loop.ipynb) for the shortened brief, repeated fixture evaluations, and one-batch replay. Both notebooks use GPT-OSS, Qwen3-VL, SANA, and WAN through services on the Mac. Read [report.md](report.md) for the comparison with the original coursework.

## Setup while online

Use the existing `ai-studio` Python 3.12 environment on the Mac. The startup script defaults to the existing Conda interpreter on `/Volumes/Patriot`. Set `AI_STUDIO_PYTHON` when using a different installation. To prepare a new environment, install the versions exercised on this Mac and register its Jupyter kernel.

```bash
export AI_STUDIO_PYTHON="/Volumes/Patriot/Users/peter/Downloads/anaconda3/envs/ai-studio/bin/python"
"$AI_STUDIO_PYTHON" -m pip install \
  'pydantic-ai-slim[openai]==2.77.0' 'torch==2.15.0' 'diffusers==0.43.0' \
  'transformers==5.24.1' 'accelerate==1.16.0' 'sentencepiece==0.2.3' \
  'fastapi==0.165.0' 'uvicorn==0.55.0' 'python-multipart==0.0.34' \
  'imageio==2.38.2' 'imageio-ffmpeg==0.8.2' 'jupyterlab==4.6.6' \
  Pillow requests protobuf
"$AI_STUDIO_PYTHON" -m ipykernel install --user --name ai-studio --display-name "Python (AI-Studio)"
```

Download the two Ollama tags into the model directory used by your Ollama installation. On this Mac that is `/Volumes/BadSea/Ollama/models`. Download both diffusion snapshots into the Hugging Face cache. The existing cache already has both snapshots.

```bash
ollama pull gpt-oss:20b
ollama pull qwen3-vl:4b

export HF_HOME=/Volumes/BadSea/HuggingFace
"$AI_STUDIO_PYTHON" - <<'PY'
from huggingface_hub import snapshot_download
from local_config import SANA_MODEL, WAN_MODEL

for model in (SANA_MODEL, WAN_MODEL):
    snapshot_download(model)
PY
```

Keep the four original course fixtures in `../assets/judge-fixtures/` or in `judge-fixtures/` beside the notebook. They are included in this checkout.

## Start, run, and stop

Start Ollama in one terminal if it is not already running. Use a single loaded model and a single parallel request for predictable memory use. If a service already owns port 11434, either use it or set `OLLAMA_HOST` to a free loopback port and set `OLLAMA_URL` accordingly in the other terminals. Reuse the same Ollama model directory.

```bash
OLLAMA_NO_CLOUD=1 OLLAMA_MAX_LOADED_MODELS=1 OLLAMA_NUM_PARALLEL=1 \
  OLLAMA_CONTEXT_LENGTH=8192 ollama serve
```

Start the two diffusion services in a second terminal from this directory. Start Jupyter in a third terminal and select **Python (AI-Studio)**.

```bash
./local-services.sh start
```

```bash
"$AI_STUDIO_PYTHON" -m jupyterlab --no-browser --ip=127.0.0.1
```

Ports 8001 and 8002 serve SANA and WAN. Use the supervisor for the managed M6 workflow. `GET /health` reports service availability, and `GET /status` shows whether the service is busy, its phase, and Job progress. Downloaded output and timing files are written under `out/jobs/`. The Endpoint writes its PNGs under `out/quickstart/`.

Q6 uses the recorded fixtures with `Card(max_batches=1)`. For a real review-and-retry run, change the run cell to `Card(max_batches=2, replay=False)`. The review agent sends an approved keyframe to WAN. If it exhausts its batches without a PASS, the card ends with no clip.

Stop the diffusion supervisor with `./local-services.sh stop` or Ctrl-C in its terminal. Ctrl-C also stops your foreground Ollama service. Stop Jupyter when finished. Download the results before stopping diffusion, since the server’s Job registry and artifacts are temporary.

## Settings

Set overrides in the shell before starting the services and Jupyter. The notebooks read the process environment.

| Variable | Default |
| --- | --- |
| `OLLAMA_URL` | `http://127.0.0.1:11434/v1` |
| `SANA_URL`, `VIDEO_URL` | `http://127.0.0.1:8001`, `http://127.0.0.1:8002` |
| `LOCAL_AGENT_MODEL`, `LOCAL_JUDGE_MODEL` | `gpt-oss:20b`, `qwen3-vl:4b` |
| `LOCAL_JUDGE_MAX_TOKENS` | `4096` per judge response, including reasoning when the model uses it |
| `LOCAL_SANA_MODEL`, `LOCAL_WAN_MODEL` | The SANA 1600M and WAN 2.2 TI2V 5B snapshots in [local_config.py](local_config.py) |
| `HF_HOME` | `/Volumes/BadSea/HuggingFace` |
| `LOCAL_IMAGE_STEPS` | `20`, with the course’s 832×480 keyframe size and seed 7 |
| `LOCAL_VIDEO_BACKEND` | `wan` |
| `LOCAL_VIDEO_PROFILE` | `short` |
| `LOCAL_GPU_HOURLY_RATE` | `0.97` USD/hour |
| `LOCAL_MEMORY_LOCK` | A per-user lock file in the system temporary directory |

| WAN profile | Resolution | Frames at 16 FPS | Steps |
| --- | --- | ---: | ---: |
| `smoke` | 512×288 | 9 | 2 |
| `short` | 512×288 | 17 | 20 |
| `card` | 640×368 | 33 | 20 |

Cold model loading can take minutes from the external drive. The supervisor serializes each notebook Ollama request and each diffusion stage with an OS file lock shared by all managed processes. Before diffusion, the server sends native Ollama unload requests and checks that the model list is empty. The diffusion service loads for the stage, keeps the model for every image in its batch, drops weights, synchronizes MPS and clears its cache before releasing the lock. Keep other GPU-intensive apps and direct model clients idle during these runs because they use their own scheduling.

The cost estimate uses active Job time, including loading, generation, and artifact handling. It excludes time waiting in that server’s queue and inference in the agent or judge. Inspect `metrics.json` beside each artifact for the measured times. A failed Job surfaces its state and error details. Cancellation of an active Job takes effect at a pipeline checkpoint. Stalled MPS operations may require stopping the supervisor.

## Smoke test

Run this with both diffusion services and Ollama up. `--full` exercises the agent’s Endpoint calls, Q2, all 18 Q4/Q5 fixture evaluations, Q6, the rejection gate, and a real WAN clip. The smoke test tries the generated batch against a bicycle brief and uses the approved telescope fixture when that batch yields no PASS. Add `--live-card` to also have the review agent generate and judge its own images. For a fast diagnostic run set `LOCAL_IMAGE_STEPS=4 LOCAL_VIDEO_PROFILE=smoke` in the smoke test environment.

```bash
"$AI_STUDIO_PYTHON" -u smoke-local.py --full
"$AI_STUDIO_PYTHON" -m unittest -v test_local_jobs.LocalJobsTest
```

To verify with external network access blocked, run all three processes under the same macOS loopback-only profile, or disconnect external networking while keeping loopback. The `--offline` flag specifically checks for a policy that returns permission denied for an external TCP socket.

```bash
cat > /tmp/ai-studio-loopback.sb <<'PROFILE'
(version 1)
(allow default)
(deny network*)
(allow network-bind (local ip "localhost:*"))
(allow network-inbound (local ip "localhost:*"))
(allow network-outbound (remote ip "localhost:*"))
PROFILE

# In separate terminals after stopping the corresponding unrestricted services.
OLLAMA_NO_CLOUD=1 OLLAMA_MAX_LOADED_MODELS=1 OLLAMA_NUM_PARALLEL=1 \
  OLLAMA_CONTEXT_LENGTH=8192 sandbox-exec -f /tmp/ai-studio-loopback.sb ollama serve
sandbox-exec -f /tmp/ai-studio-loopback.sb ./local-services.sh start
sandbox-exec -f /tmp/ai-studio-loopback.sb "$AI_STUDIO_PYTHON" -u smoke-local.py --offline --full
```

Fixture verdicts and tool calls can differ from the cloud workflow. The gate trusts the validated judge verdict, so a false PASS can still yield a clip. Video profiles trade length and resolution for memory headroom. The LTX-2.3 MLX Q4 investigation is in [report.md](report.md).

This is part of the course: https://github.com/DataTalksClub/production-ai-agents-for-media-generation/tree/main
@DataTalksClub @Nebius
