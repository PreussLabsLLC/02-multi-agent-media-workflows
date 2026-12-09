"""Single-process GPU scheduling and HTTP Job management."""

import logging
import tempfile
import threading
import time
import traceback
import uuid
from collections import deque
from contextlib import contextmanager, nullcontext
from copy import deepcopy
from dataclasses import dataclass, field
from datetime import datetime, timezone
from pathlib import Path

from fastapi import FastAPI, HTTPException, Response
from pydantic import BaseModel, Field

FINAL = frozenset({"COMPLETED", "FAILED", "ERROR", "CANCELLED"})
JOBS_PATH = "/ai/v1/jobs"
logger = logging.getLogger(__name__)


def timestamp():
    return datetime.now(timezone.utc).isoformat().replace("+00:00", "Z")


class Submission(BaseModel):
    name: str = Field(min_length=1, max_length=200)
    request: dict


class Cancellation(BaseModel):
    id: str


class JobCancelled(Exception):
    pass


@dataclass
class Work:
    record: dict
    request: object
    queued_at: float = field(default_factory=time.monotonic)
    started: float | None = None
    loading_s: float = 0
    latency_s: list[float] = field(default_factory=list)
    artifacts: list[str] = field(default_factory=list)
    directory: tempfile.TemporaryDirectory | None = None
    downloads: int = 0

    @property
    def status(self):
        return self.record["status"]


class GPUJobManager:
    def __init__(self, server, device, load, unload, execute, *, slot=None):
        self.server = server
        self.device = device
        self.load = load
        self.unload = unload
        self.execute = execute
        self.slot = slot
        self.condition = threading.Condition()
        self.jobs = {}
        self.queue = deque()
        self.active = None
        self.phase = "idle"
        self.model_loaded = False
        self.closing = False
        self.worker = threading.Thread(
            target=self._worker, name=f"{server}-jobs", daemon=True
        )
        self.worker.start()

    def status(self):
        with self.condition:
            progress = self.jobs[self.active].record["local"]["progress"] if self.active in self.jobs else None
            return dict(
                server=self.server, device=self.device, state="RUNNING",
                model_loaded=self.model_loaded, busy=self.phase != "idle",
                phase=self.phase, active_job=self.active, queued_jobs=len(self.queue),
                progress=deepcopy(progress),
            )

    @contextmanager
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

    def run_sync(self, operation, *, phase="generating", needs_model=True, metrics=None):
        with self.condition:
            if self.closing or self.phase != "idle" or self.queue:
                raise HTTPException(503, "GPU slot unavailable", headers={"Retry-After": "5"})
            self.phase = "waiting_for_memory" if self.slot else phase
            was_cold = not self.model_loaded
        started = None
        try:
            with self._stage(needs_model):
                started = time.monotonic()
                with self.condition:
                    self.phase = phase
                if needs_model:
                    self._ensure_model(phase)
                if metrics is not None:
                    metrics["loading_s"] = time.monotonic() - started if needs_model and was_cold else 0
                return operation()
        finally:
            if metrics is not None:
                metrics["active_s"] = time.monotonic() - started if started is not None else 0
            with self.condition:
                self.phase = "idle"
                self.condition.notify_all()

    def unload_model(self):
        def unload():
            with self.condition:
                self.model_loaded = False
            self.unload()

        self.run_sync(unload, phase="unloading", needs_model=False)

    def _ensure_model(self, next_phase):
        with self.condition:
            if self.model_loaded:
                return
            self.phase = "loading"
        self.load()
        with self.condition:
            self.model_loaded = True
            self.phase = next_phase

    def submit(self, name, request, total):
        with self.condition:
            if self.closing:
                raise HTTPException(503, "Server is shutting down")
            job_id = f"local-{uuid.uuid4().hex}"
            record = {
                "metadata": {"id": job_id, "name": name, "created_at": timestamp()},
                "status": {"state": "PROVISIONING", "state_details": {},
                           "started_at": None, "finished_at": None},
                "local": {"model": self.server, "device": self.device, "busy": False,
                          "phase": "queued", "progress": {"completed": 0, "total": total}},
            }
            self.jobs[job_id] = Work(record, request)
            self.queue.append(job_id)
            self.condition.notify_all()
            return deepcopy(record)

    def _get(self, job_id):
        try:
            return self.jobs[job_id]
        except KeyError:
            raise HTTPException(404, "Unknown Job") from None

    def get(self, job_id):
        with self.condition:
            return deepcopy(self._get(job_id).record)

    def list(self):
        with self.condition:
            return {"items": [deepcopy(work.record) for work in self.jobs.values()]}

    def cancel(self, job_id):
        with self.condition:
            work = self._get(job_id)
            if work.status["state"] == "PROVISIONING":
                self.queue.remove(job_id)
                self._finish(work, "CANCELLED")
            elif work.status["state"] not in FINAL | {"DELETING"}:
                work.status["state"] = "CANCELLING"
            return deepcopy(work.record)

    def delete(self, job_id):
        with self.condition:
            work = self._get(job_id)
            previous = work.status["state"]
            if previous not in FINAL:
                raise HTTPException(409, "Cancel and wait before deleting an active Job")
            if work.downloads:
                raise HTTPException(409, "Artifact download in progress")
            work.status["state"] = "DELETING"
        try:
            if work.directory:
                work.directory.cleanup()
        except OSError as exc:
            with self.condition:
                work.status["state"] = previous
            raise HTTPException(500, "Could not remove Job artifacts") from exc
        with self.condition:
            del self.jobs[job_id]

    def _completed(self, job_id):
        work = self._get(job_id)
        if work.status["state"] != "COMPLETED":
            raise HTTPException(409, "Job results are unavailable")
        return work

    def result(self, job_id):
        with self.condition:
            work = self._completed(job_id)
            return {"artifacts": list(work.artifacts), "metrics": deepcopy(work.record["local"]["metrics"])}

    def artifact(self, job_id, name):
        with self.condition:
            work = self._completed(job_id)
            if name not in work.artifacts:
                raise HTTPException(404, "Unknown artifact")
            path = Path(work.directory.name) / name
            work.downloads += 1
        try:
            return path.read_bytes()
        finally:
            with self.condition:
                work.downloads -= 1

    def _finish(self, work, state, details=None):
        ended = time.monotonic()
        active_s = ended - work.started if work.started is not None else 0
        metrics = {
            "latency_s": list(work.latency_s),
            "queue_s": (work.started if work.started is not None else ended) - work.queued_at,
            "loading_s": work.loading_s,
            "generation_s": sum(work.latency_s),
            "active_s": active_s,
            "total_s": ended - work.queued_at,
        }
        work.record["local"].update(busy=False, phase="finished", metrics=metrics)
        work.status.update(state=state, finished_at=timestamp(), state_details=details or {})
        work.request = None

    def _worker(self):
        while True:
            with self.condition:
                self.condition.wait_for(
                    lambda: self.closing or (self.queue and self.phase == "idle")
                )
                if self.closing:
                    return
                job_id = self.queue.popleft()
                work = self.jobs[job_id]
                self.active = job_id
                self.phase = "waiting_for_memory" if self.slot else "preparing"
                work.status["state"] = "STARTING"
                work.record["local"].update(busy=True, phase=self.phase)
            self._run(job_id, work)

    def _run(self, job_id, work):
        def check_cancelled():
            with self.condition:
                if work.status["state"] == "CANCELLING":
                    raise JobCancelled()

        def completed_item(seconds):
            with self.condition:
                work.latency_s.append(seconds)
                work.record["local"]["progress"]["completed"] += 1
            check_cancelled()

        state, details = "COMPLETED", None
        error_code = "MemoryHandoffFailed"
        try:
            check_cancelled()
            with self._stage():
                with self.condition:
                    check_cancelled()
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
        with self.condition:
            self.closing = True
            for job_id in list(self.queue):
                self.cancel(job_id)
            if self.active:
                self.cancel(self.active)
            self.condition.notify_all()
        self.worker.join()
        with self.condition:
            self.condition.wait_for(lambda: self.phase == "idle")
        try:
            if self.model_loaded:
                self.unload()
        finally:
            for work in self.jobs.values():
                if work.directory:
                    work.directory.cleanup()


def install_job_routes(app: FastAPI, validate, model_id):
    def manager():
        return app.state.gpu

    @app.get("/status")
    async def status():
        return manager().status()

    @app.get("/v1/models")
    def models():
        # The course uses this probe for model readiness.
        result = {"object": "list", "data": [{"id": model_id, "object": "model"}]}
        gpu = manager()
        if not gpu.slot and not gpu.status()["model_loaded"]:
            return gpu.run_sync(lambda: result, phase="preparing")
        return result

    @app.post("/model/unload", status_code=204)
    def unload_model():
        manager().unload_model()
        return Response(status_code=204)

    @app.post(JOBS_PATH, status_code=202)
    def submit(body: Submission):
        request, total = validate(body.request)
        return manager().submit(body.name, request, total)

    @app.get(JOBS_PATH)
    def list_jobs():
        return manager().list()

    @app.post(f"{JOBS_PATH}/cancel")
    def cancel(body: Cancellation):
        return manager().cancel(body.id)

    @app.get(f"{JOBS_PATH}/{{job_id}}")
    def get(job_id: str):
        return manager().get(job_id)

    @app.delete(f"{JOBS_PATH}/{{job_id}}", status_code=204)
    def delete(job_id: str):
        manager().delete(job_id)
        return Response(status_code=204)

    @app.get(f"{JOBS_PATH}/{{job_id}}/result")
    def result(job_id: str):
        return manager().result(job_id)

    @app.get(f"{JOBS_PATH}/{{job_id}}/artifacts/{{name}}")
    def artifact(job_id: str, name: str):
        return Response(manager().artifact(job_id, name), media_type="application/octet-stream")
