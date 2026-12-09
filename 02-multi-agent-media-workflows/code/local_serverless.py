
"""
Local replacement for nebius_serverless.

Uses persistent local inference servers instead of
cloud GPU containers, Docker and S3.
"""

import base64
import json
import re
import tempfile
import time
import uuid
import requests

from pathlib import Path
from datetime import datetime
from typing import Literal

from local_config import SANA_URL, VIDEO_URL


# --------------------------------------------------
# Local server configuration
# --------------------------------------------------

SERVERS = {
    "sana": SANA_URL,
    "wan": VIDEO_URL,
}

JOBS_PATH = "/ai/v1/jobs"
FINAL = frozenset({"COMPLETED", "FAILED", "ERROR", "CANCELLED"})


def timeout_seconds(value):
    if isinstance(value, (int, float)):
        seconds = float(value)
    else:
        match = re.fullmatch(r"(\d+(?:\.\d+)?)([smh])", value)
        if not match:
            raise ValueError(f"Invalid timeout {value!r}")
        seconds = float(match[1]) * {"s": 1, "m": 60, "h": 3600}[match[2]]
    if not 0 < seconds < float("inf"):
        raise ValueError("Timeout must be positive and finite")
    return seconds


# --------------------------------------------------
# Registry and bookkeeping
# Preserve across importlib.reload()
# --------------------------------------------------

if "_registry" not in globals():
    _registry = {}

if "endpoints" not in globals():
    endpoints = {}

if "running_since" not in globals():
    running_since = {}


# --------------------------------------------------
# Model resolution
# --------------------------------------------------

def resolve_model(name="", image=""):
    for model in SERVERS:
        if model in image.lower():
            return model
        if model in name.lower():
            return model

    raise ValueError(
        f"No local server mapping for {name=} {image=}"
    )


# --------------------------------------------------
# Nebius-compatible Endpoint
# --------------------------------------------------

class Endpoint:

    def __init__(
        self,
        name,
        image="",
        port=8000,
        **kwargs,
    ):
        self.name = name
        self.image = image
        self.model = resolve_model(name, image)

        self.id = f"local-{uuid.uuid4().hex[:12]}"
        self.url = SERVERS[self.model]
        self.token = ""
        self.status = "STOPPED"

    def create(self):
        _registry[self.id] = self
        self.start()
        return self

    def start(self):
        self.status = "STARTING"
        return self

    def wait(self, timeout="30m", *, probe=None, until="ready", token=None, quiet=False, interval=10):
        probe = probe or "/health"
        state = until.upper()
        if state == "STOPPED":
            if self.status != state:
                raise RuntimeError(f"Endpoint {self.id} is {self.status}; call stop() first")
            return self
        if state not in {"READY", "RUNNING"}:
            raise ValueError("Endpoint wait supports ready and stopped")
        if interval <= 0:
            raise ValueError("Polling interval must be positive")
        deadline = time.monotonic() + timeout_seconds(timeout)
        last_error = None
        while (remaining := deadline - time.monotonic()) > 0:
            try:
                response = requests.get(self.url.rstrip("/") + probe, timeout=min(remaining, 10),
                                        headers={"Authorization": f"Bearer {token}"} if token else None)
                # Older local services expose only their health probe.
                if response.status_code == 404 and probe == "/v1/models":
                    remaining = deadline - time.monotonic()
                    if remaining <= 0:
                        break
                    response = requests.get(self.url.rstrip("/") + "/health", timeout=min(remaining, 10))
                response.raise_for_status()
                self.status = "RUNNING"
                return self
            except requests.RequestException as exc:
                last_error = exc
                time.sleep(max(0, min(interval, deadline - time.monotonic())))
        self.status = "ERROR"
        raise TimeoutError(f"Endpoint {self.id} did not become ready") from last_error

    def stop(self):
        # Virtual stop only.
        # The physical inference server remains running.
        self.status = "STOPPED"
        return self

    def delete(self):
        self.stop()
        _registry.pop(self.id, None)

        if endpoints.get(self.model) is self:
            endpoints.pop(self.model, None)
            running_since.pop(self.model, None)

        self.status = "DELETED"
        return self

    def __repr__(self):
        return (
            f"Endpoint(name={self.name!r}, "
            f"id={self.id!r}, "
            f"status={self.status!r}, "
            f"url={self.url!r})"
        )


# --------------------------------------------------
# Endpoint discovery and cleanup
# --------------------------------------------------

def agent_endpoints():
    return [
        ep for ep in _registry.values()
        if ep.name.startswith("agent-")
    ]


def delete_agent_endpoints():
    for ep in agent_endpoints():
        print(f"Deleting {ep.name}: {ep.id}")
        ep.delete()


# --------------------------------------------------
# Start or reuse a local endpoint
# --------------------------------------------------

def start_endpoint(
    model: Literal["sana", "wan"]
) -> str:
    """
    Connect to a local GPU endpoint and verify readiness.
    A running endpoint is reused.
    """

    endpoint = endpoints.get(model)

    if endpoint is None:
        name = (
            f"agent-{model}-"
            f"{datetime.now():%Y%m%d-%H%M%S}"
        )

        endpoint = Endpoint(
            name=name,
            image=f"{model}-serve",
            port=8000,
        ).create()

        endpoints[model] = endpoint
        running_since[model] = time.monotonic()

        print(f"Connected {name}: {endpoint.id}")

    elif (
        model not in running_since
        or endpoint.status != "RUNNING"
    ):
        endpoint.start()
        running_since[model] = time.monotonic()

    endpoint.wait("30m", probe="/v1/models")

    if endpoint.status != "RUNNING":
        raise RuntimeError(
            f"The {model} endpoint is {endpoint.status}"
        )

    return f"The {model} endpoint is ready"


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
        return self

    def delete(self):
        self._call("DELETE", self._resource())
        self.record["status"]["state"] = "DELETED"
        return self

    def download_results(self, destination):
        resource = self._resource()
        manifest = self._call("GET", resource + "/result").json()
        destination = Path(destination)
        destination.mkdir(parents=True, exist_ok=True)
        metadata = dict(self.request)
        if self._keyframe_data is not None:
            filename = "keyframe" + self.keyframe.suffix.lower()
            metadata["keyframe"] = filename
        paths = []
        # Stage the full download so interrupted transfers cannot look complete.
        with tempfile.TemporaryDirectory(dir=destination) as temporary:
            stage = Path(temporary)
            if self._keyframe_data is not None:
                (stage / filename).write_bytes(self._keyframe_data)
            for name in manifest["artifacts"]:
                if not re.fullmatch(r"[a-zA-Z0-9][a-zA-Z0-9._-]*", name):
                    raise ValueError(f"Invalid artifact name {name!r}")
                with self._call(
                    "GET", resource + f"/artifacts/{name}", stream=True, timeout=60
                ) as response, (stage / name).open("wb") as stream:
                    for chunk in response.iter_content(1024 * 1024):
                        stream.write(chunk)
                paths.append(str(destination / name))
            for name, data in (("request.json", metadata), ("metrics.json", manifest["metrics"])):
                (stage / name).write_text(json.dumps(data, indent=2), encoding="utf-8")
            for file in stage.iterdir():
                file.replace(destination / file.name)
        return paths
