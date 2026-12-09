"""Host-wide advisory lock for the notebook and managed inference services."""

import asyncio
import fcntl
import time
from contextlib import asynccontextmanager, contextmanager

import requests

from local_config import MEMORY_LOCK, OLLAMA_API, OLLAMA_URL, loopback_address


@asynccontextmanager
async def agent_slot():
    # Acquire asynchronously so a pending diffusion Job cannot block a notebook event loop.
    with MEMORY_LOCK.open("a") as lock:
        while True:
            try:
                fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
                break
            except BlockingIOError:
                await asyncio.sleep(0.2)
        yield


def unload_ollama():
    loopback_address(OLLAMA_URL)
    with requests.Session() as session:
        session.trust_env = False

        def loaded():
            response = session.get(f"{OLLAMA_API}/ps", timeout=10)
            response.raise_for_status()
            return response.json()["models"]

        for model in loaded():
            response = session.post(
                f"{OLLAMA_API}/generate",
                json={"model": model["name"], "keep_alive": 0, "stream": False},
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
