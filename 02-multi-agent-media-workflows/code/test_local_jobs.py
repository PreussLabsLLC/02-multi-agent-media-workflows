"""Exercise both HTTP servers with deterministic inference backends."""
import importlib.util
import json
import os
import socket
import tempfile
import threading
import time
import unittest
from contextlib import contextmanager
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

import requests
import uvicorn
from PIL import Image

import local_serverless as ns


def load_module(name, filename):
    spec = importlib.util.spec_from_file_location(name, Path(__file__).parent / filename)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


@contextmanager
def run_http(app):
    with socket.socket() as listener:
        listener.bind(("127.0.0.1", 0))
        server = uvicorn.Server(uvicorn.Config(app, log_level="warning"))
        thread = threading.Thread(target=server.run, kwargs={"sockets": [listener]})
        url = f"http://127.0.0.1:{listener.getsockname()[1]}"
        thread.start()
        try:
            deadline = time.monotonic() + 5
            while not server.started:
                if not thread.is_alive() or time.monotonic() > deadline:
                    raise RuntimeError("Test server failed to start")
                time.sleep(0.01)
            yield url
        finally:
            server.should_exit = True
            thread.join(10)
            if thread.is_alive():
                raise RuntimeError("Test server failed to stop")


class LocalJobsTest(unittest.TestCase):
    def test_local_http_workflow(self):
        sana = load_module("local_sana", "sana-server.py")
        wan = load_module("local_wan", "wan-server/wan-server.py")
        loading = threading.Event()
        generating = threading.Event()
        allow_load = threading.Event()
        allow_generation = threading.Event()
        video_started = threading.Event()
        allow_video = threading.Event()
        loads = {"sana": 0, "wan": 0}
        unloading = threading.Event()
        allow_unload = threading.Event()

        def wan_unload():
            unloading.set()
            if not allow_unload.wait(5):
                raise RuntimeError("test unload timed out")

        def sana_load():
            loads["sana"] += 1
            loading.set()
            if not allow_load.wait(5):
                raise RuntimeError("test load timed out")

        def sana_pipe(**params):
            if params["prompt"] == "fail":
                raise ValueError("inference failed")
            generating.set()
            if not allow_generation.wait(5):
                raise RuntimeError("test inference timed out")
            callback = params.get("callback_on_step_end")
            if callback:
                callback(None, 0, None, {})
            return SimpleNamespace(images=[Image.new("RGB", (params["width"], params["height"]))])

        def wan_load():
            loads["wan"] += 1

        def wan_pipe(**params):
            self.assertEqual(params["image"].size, (params["width"], params["height"]))
            video_started.set()
            if not allow_video.wait(5):
                raise RuntimeError("test video timed out")
            params["callback_on_step_end"](None, 0, None, {})
            return SimpleNamespace(frames=[[params["image"]]])

        def export(frames, path, **params):
            Path(path).write_bytes(b"test video")

        def get(url, path):
            response = requests.get(url + path, timeout=2)
            response.raise_for_status()
            return response.json()

        def image_job(*prompts):
            return ns.Job("agent-test", "sana", {
                "kind": "images", "prompts": list(prompts), "width": 64, "height": 32,
            }).create()

        with (
            patch.object(sana, "load_model", sana_load),
            patch.object(sana, "unload_model"),
            patch.object(sana, "pipe", sana_pipe),
            patch.object(sana.torch.mps, "synchronize"),
            patch.object(wan, "load_model", wan_load),
            patch.object(wan, "unload_model", wan_unload),
            patch.object(wan, "memory", return_value="test device"),
            patch.object(wan, "pipe", wan_pipe),
            patch.object(wan, "export_to_video", export),
            patch.object(wan.torch.cuda, "synchronize"),
            patch.object(wan.torch.cuda, "reset_peak_memory_stats"),
            run_http(sana.app) as sana_url,
            run_http(wan.app) as wan_url,
            patch.dict(ns.SERVERS, {"sana": sana_url, "wan": wan_url}),
            tempfile.TemporaryDirectory() as tmp,
        ):
            self.assertFalse(get(sana_url, "/status")["busy"])
            self.assertFalse(get(wan_url, "/status")["busy"])
            batch = image_job("one", "two", "three", "four")
            self.assertEqual(batch.status, "PROVISIONING")
            self.assertTrue(loading.wait(2))
            self.assertEqual(batch.get().status, "STARTING")
            self.assertEqual(get(sana_url, "/health")["status"], "ready")
            status = get(sana_url, "/status")
            self.assertEqual(status["phase"], "loading")
            self.assertTrue(status["busy"])
            self.assertFalse(status["model_loaded"])
            queued = image_job("queued")
            self.assertEqual(queued.get().status, "PROVISIONING")
            self.assertEqual(get(sana_url, "/status")["queued_jobs"], 1)
            self.assertEqual(queued.cancel().status, "CANCELLED")
            self.assertEqual(get(sana_url, ns.JOBS_PATH)["items"][1]["status"]["state"], "CANCELLED")
            queued.delete()
            allow_load.set()
            self.assertTrue(generating.wait(2))
            self.assertEqual(batch.get().status, "RUNNING")
            self.assertTrue(get(sana_url, "/status")["busy"])
            self.assertEqual(get(sana_url, "/health")["status"], "ready")
            busy = requests.post(sana_url + "/v1/images/generations", json={"prompt": "busy"}, timeout=2)
            self.assertEqual(busy.status_code, 503)
            self.assertIn("Retry-After", busy.headers)
            with self.assertRaises(TimeoutError):
                batch.wait(timeout=0.04, interval=0.01)
            self.assertEqual(batch.get().status, "RUNNING")
            allow_generation.set()
            self.assertEqual(batch.wait(interval=0.01).status, "COMPLETED")

            out = Path(tmp)
            paths = batch.download_results(out / "images")
            self.assertEqual(len(paths), 4)
            for path in paths:
                with Image.open(path) as image:
                    self.assertEqual((image.format, image.size), ("PNG", (64, 32)))
            metrics = json.loads((out / "images/metrics.json").read_text())
            self.assertEqual(len(metrics["latency_s"]), 4)
            self.assertGreater(metrics["loading_s"], 0)
            self.assertGreaterEqual(metrics["total_s"], metrics["active_s"])
            failed = image_job("fail").wait(interval=0.01)
            self.assertEqual(failed.status, "FAILED")
            self.assertEqual(failed.record["status"]["state_details"]["code"], "GenerationFailed")
            failed.delete()

            allow_generation.clear()
            generating.clear()
            cancelled = image_job("cancel")
            self.assertTrue(generating.wait(2))
            self.assertEqual(cancelled.cancel().status, "CANCELLING")
            self.assertTrue(get(sana_url, "/status")["busy"])

            video = ns.Job("agent-video", "wan", {
                "kind": "video", "prompt": "move", "size": "64x32",
            }, keyframe=paths[0]).create()
            self.assertTrue(video_started.wait(2))
            self.assertTrue(get(wan_url, "/status")["busy"])
            self.assertTrue(get(sana_url, "/status")["busy"])
            self.assertEqual(get(wan_url, "/health")["status"], "ok")
            with open(paths[0], "rb") as image:
                busy = requests.post(wan_url + "/v1/videos/sync", files={"input_reference": image},
                                     data={"prompt": "move", "size": "64x32"}, timeout=2)
            self.assertEqual(busy.status_code, 503)
            allow_generation.set()
            allow_video.set()
            self.assertEqual(cancelled.wait(interval=0.01).status, "CANCELLED")
            self.assertEqual(video.wait(interval=0.01).status, "COMPLETED")
            clip, = video.download_results(out / "video")
            self.assertEqual(Path(clip).read_bytes(), b"test video")
            self.assertEqual((out / "video/keyframe.png").read_bytes(), Path(paths[0]).read_bytes())
            self.assertEqual(loads, {"sana": 1, "wan": 1})

            image_response = requests.post(sana_url + "/v1/images/generations",
                                           json={"prompt": "legacy", "size": "64x32"}, timeout=2)
            self.assertTrue(image_response.json()["data"][0]["b64_json"])
            self.assertGreater(image_response.json()["local"]["active_s"], 0)
            with open(paths[0], "rb") as image:
                normal = requests.post(wan_url + "/v1/videos/sync", files={"input_reference": image},
                                       data={"prompt": "move", "size": "64x32"}, timeout=2)
            self.assertEqual(normal.content, b"test video")
            self.assertEqual(normal.headers["content-type"], "video/mp4")
            batch.delete()
            video.delete()
            self.assertTrue(Path(clip).exists())
            self.assertFalse(get(wan_url, "/status")["busy"])

            endpoint = ns.Endpoint("agent-sana-test").create()
            self.assertEqual(endpoint.wait("1s", probe="/v1/models").status, "RUNNING")
            self.assertEqual(endpoint.stop().wait("1s", until="stopped").status, "STOPPED")
            endpoint.delete()


            # Execute the lesson's tool definitions through a Pydantic AI agent.
            from pydantic_ai import Agent, ModelRetry
            from pydantic_ai.messages import ModelResponse, TextPart, ToolCallPart
            from pydantic_ai.models.function import FunctionModel
            from datetime import datetime

            from gen import video_size

            notebook_path = Path(__file__).with_name("03-gpu-tools.ipynb")
            notebook = json.loads(notebook_path.read_text())
            source = next("".join(cell["source"]) for cell in notebook["cells"]
                          if "".join(cell["source"]).startswith("MAX_OPTIONS = 4"))
            namespace = {
                "ns": ns, "Path": Path, "datetime": datetime, "ModelRetry": ModelRetry,
                "KEYFRAME_SIZE": (64, 32), "JOB_GPU_PRICE": 0.97, "jobs": [], "options": [],
                "video_size": video_size,
                "add_cost": lambda *args, **kwargs: None,
            }
            exec(compile(source, str(notebook_path), "exec"), namespace)
            download = ns.Job.download_results
            wait = ns.Job.wait

            def respond(messages, info):
                if len(messages) == 1:
                    return ModelResponse(parts=[ToolCallPart("generate_keyframe_options",
                                                            {"prompts": ["telescope in snow"]})])
                if len(messages) == 3:
                    path = namespace["options"][0][0]
                    return ModelResponse(parts=[ToolCallPart("generate_video",
                                                            {"prompt": "falling snow", "keyframe": path})])
                return ModelResponse(parts=[TextPart("Video ready")])

            use_ollama = os.getenv("LIVE_OLLAMA") == "1"
            if use_ollama:
                from local_agent_utils import lesson_model

                model = lesson_model()
            else:
                model = FunctionModel(respond)
            agent = Agent(
                model, tools=[namespace["generate_keyframe_options"], namespace["generate_video"]],
                instructions=(
                    "Make an animated card. Call generate_keyframe_options exactly once with "
                    "one prompt for a telescope in snow. Then call generate_video exactly once "
                    "with the returned path and a prompt about falling snow. Finish with the clip path."
                ),
            )
            with (
                patch.object(ns.Job, "download_results", lambda job, path: download(job, out / path.name)),
                patch.object(ns.Job, "wait", lambda job, **kwargs: wait(job, interval=0.01)),
            ):
                from pydantic_ai import UsageLimits

                answer = agent.run_sync("Make a card", usage_limits=UsageLimits(request_limit=6)).output
                if not use_ollama:
                    self.assertEqual(answer, "Video ready")
            self.assertEqual([job.status for job in namespace["jobs"]], ["COMPLETED", "COMPLETED"])
            for job in namespace["jobs"]:
                job.delete()

            unload_responses = []
            unload_thread = threading.Thread(target=lambda: unload_responses.append(
                requests.post(wan_url + "/model/unload", timeout=5)
            ))
            unload_thread.start()
            try:
                self.assertTrue(unloading.wait(2))
                wan_status = get(wan_url, "/status")
                self.assertTrue(wan_status["busy"])
                self.assertEqual(wan_status["phase"], "unloading")
                self.assertEqual(get(wan_url, "/health")["status"], "ok")
            finally:
                allow_unload.set()
                unload_thread.join(5)
            self.assertEqual(unload_responses[0].status_code, 204)
            self.assertFalse(get(wan_url, "/status")["model_loaded"])


class ManagedMemoryTest(unittest.IsolatedAsyncioTestCase):
    async def test_shared_lease_covers_ollama_handoff_and_diffusion_unload(self):
        import asyncio

        import local_memory
        from gpu_job_manager import GPUJobManager

        events = []

        def manager(name):
            def load():
                events.append((name, "load"))

            def unload():
                events.append((name, "unload"))

            def execute(request, directory, check_cancelled, completed_item):
                completed_item(0)
                return []

            return GPUJobManager(name, "test", load, unload, execute, slot=local_memory.diffusion_slot)

        with (
            tempfile.TemporaryDirectory() as directory,
            patch.object(local_memory, "MEMORY_LOCK", Path(directory) / "memory.lock"),
            patch.object(local_memory, "unload_ollama", lambda: events.append(("ollama", "unload"))),
        ):
            managers = [manager("sana"), manager("wan")]
            try:
                async with local_memory.agent_slot():
                    ids = [gpu.submit(gpu.server, None, 1)["metadata"]["id"] for gpu in managers]
                    await asyncio.sleep(0.1)
                    self.assertEqual(events, [])
                    self.assertTrue(all(gpu.status()["busy"] for gpu in managers))
                    self.assertTrue(all(gpu.status()["phase"] == "waiting_for_memory" for gpu in managers))

                async with asyncio.timeout(2):
                    while any(gpu.status()["busy"] for gpu in managers):
                        await asyncio.sleep(0.01)
                for gpu, job_id in zip(managers, ids, strict=True):
                    record = gpu.get(job_id)
                    self.assertEqual(record["status"]["state"], "COMPLETED")
                    self.assertGreater(record["local"]["metrics"]["queue_s"], 0.05)
                    self.assertFalse(gpu.status()["model_loaded"])
                self.assertEqual(len(events), 6)
                for index in (0, 3):
                    self.assertEqual(events[index], ("ollama", "unload"))
                    first, second = events[index + 1:index + 3]
                    self.assertEqual(first[0], second[0])
                    self.assertEqual((first[1], second[1]), ("load", "unload"))
            finally:
                for gpu in managers:
                    gpu.close()


@unittest.skipUnless(os.getenv("LIVE_SANA") == "1", "set LIVE_SANA=1 to run real MPS inference")
class LiveSanaTest(unittest.TestCase):
    def test_four_course_keyframes(self):
        sana = load_module("live_sana", "sana-server.py")
        with run_http(sana.app) as url, patch.dict(ns.SERVERS, {"sana": url}):
            self.assertFalse(requests.get(url + "/status", timeout=3).json()["busy"])
            job = ns.Job("live-sana-test", "sana", {
                "kind": "images", "prompts": ["A telescope in snow"] * 4,
                "width": 832, "height": 480, "num_inference_steps": 2,
            }).create()
            observed = set()
            deadline = time.monotonic() + 600
            while time.monotonic() < deadline and job.get().status not in ns.FINAL:
                status = requests.get(url + "/status", timeout=3).json()
                observed.add(status["phase"])
                if status["phase"] in {"loading", "generating"}:
                    self.assertTrue(status["busy"])
                self.assertEqual(requests.get(url + "/health", timeout=3).status_code, 200)
                time.sleep(0.05)
            self.assertEqual(job.status, "COMPLETED", job.record)
            self.assertTrue({"loading", "generating"} <= observed, observed)
            with tempfile.TemporaryDirectory() as directory:
                paths = job.download_results(directory)
                self.assertEqual(len(paths), 4)
                for path in paths:
                    with Image.open(path) as image:
                        self.assertEqual((image.format, image.size), ("PNG", (832, 480)))
            print("SANA hardware phases:", sorted(observed))
            print("SANA hardware metrics:", job.record["local"]["metrics"])
            follow_up = ns.Job("live-sana-warm", "sana", {
                "kind": "images", "prompts": ["A telescope"], "width": 256, "height": 256,
                "num_inference_steps": 2,
            }).create().wait(timeout=90, interval=0.1)
            self.assertEqual(follow_up.status, "COMPLETED", follow_up.record)
            self.assertEqual(follow_up.record["local"]["metrics"]["loading_s"], 0)
            follow_up.delete()
            job.delete()


if __name__ == "__main__":
    unittest.main()
