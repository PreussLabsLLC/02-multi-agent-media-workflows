"""One model per process. The controller owns the queue and sends one order at a time."""

import contextlib
import json
import os
import runpy
import sys
import time
from pathlib import Path

from local_batch_store import M2, publish, read


def main(folder, output):
    def reply(**event):
        print(json.dumps(event), file=output, flush=True)

    config = read(folder / "manifest.json")["config"]
    mock = config["mock"]
    with contextlib.ExitStack() as stack:
        model_load_s = memory_wait_s = 0
        if not mock:
            from local_config import HF_HOME
            from local_memory import diffusion_slot

            os.environ.update(HF_HOME=HF_HOME, HF_HUB_OFFLINE="1", PYTORCH_ENABLE_MPS_FALLBACK="1")
            start = time.monotonic()
            stack.enter_context(diffusion_slot())
            memory_wait_s = time.monotonic() - start
            api = runpy.run_path(str(M2 / "sana-server.py"))
            # Pin the cached snapshot even if refs/main changes during a run.
            start = time.monotonic()
            api["load_model"](config["snapshot"])
            model_load_s = time.monotonic() - start
            stack.callback(api["unload_model"])
        reply(ready=True, model_load_s=model_load_s, memory_wait_s=memory_wait_s)
        for line in sys.stdin:
            req, attempt, signal_start = json.loads(line)
            if signal_start:
                reply(drawing=req["id"])
            start = time.monotonic()
            try:
                if mock:
                    from PIL import Image

                    time.sleep(config["delay"])
                    image = Image.new("RGB", (req["size"],) * 2, req["seed"] % 16777216)
                    elapsed = time.monotonic() - start
                else:
                    params = api["ImageRequest"](
                        prompt=req["prompt"],
                        seed=req["seed"],
                        negative_prompt=req["negative"],
                        num_inference_steps=req["steps"],
                        guidance_scale=req["guidance"],
                    )
                    image, elapsed = api["infer"](params, req["size"], req["size"])
                reply(receipt=publish(folder, req, image, attempt, elapsed))
            except Exception as exc:
                reply(error=repr(exc))


if __name__ == "__main__":
    with contextlib.redirect_stdout(sys.stderr):
        main(Path(sys.argv[1]), sys.__stdout__)
