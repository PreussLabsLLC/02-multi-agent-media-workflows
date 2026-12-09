"""Supervise the two loopback diffusion servers in the foreground."""

import argparse
import fcntl
import os
import signal
import subprocess
import sys

import requests

from local_config import HF_HOME, MEMORY_LOCK, OLLAMA_URL, SANA_URL, VIDEO_URL, loopback_address

PID_FILE = MEMORY_LOCK.with_suffix(".services")
SCRIPTS = ("sana-server.py", "wan-mps-server.py")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("action", choices=("start", "stop"))
    args = parser.parse_args()
    with PID_FILE.open("a+") as state:
        try:
            fcntl.flock(state, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except BlockingIOError:
            if args.action == "start":
                parser.error("The local services are already starting or running")
            state.seek(0)
            pid = state.read().strip()
            if not pid:
                parser.error("The supervisor is starting. Try stopping again in a moment.")
            os.kill(int(pid), signal.SIGTERM)
            fcntl.flock(state, fcntl.LOCK_EX)
            return
        if args.action == "stop":
            print("Local diffusion supervisor is stopped.")
            return

        state.seek(0)
        state.truncate()
        state.write(str(os.getpid()))
        state.flush()

        children = []
        stopping = False

        def stop(signum, frame):
            nonlocal stopping
            stopping = True

        signal.signal(signal.SIGTERM, stop)
        signal.signal(signal.SIGINT, stop)

        for url in (OLLAMA_URL, SANA_URL, VIDEO_URL):
            loopback_address(url)
        with requests.Session() as session:
            session.trust_env = False
            try:
                response = session.get(OLLAMA_URL.removesuffix("/v1") + "/api/tags", timeout=5)
                response.raise_for_status()
            except requests.RequestException as exc:
                parser.error(f"Start Ollama at {OLLAMA_URL} first ({exc})")

        env = dict(
            os.environ, LOCAL_MANAGED_DIFFUSION="1", HF_HOME=HF_HOME,
            HF_HUB_OFFLINE="1", TRANSFORMERS_OFFLINE="1",
            PYTORCH_ENABLE_MPS_FALLBACK="1",
        )
        try:
            for script in SCRIPTS:
                if not stopping:
                    children.append(subprocess.Popen([sys.executable, "-u", script], env=env))
            while not stopping:
                for script, process in zip(SCRIPTS, children):
                    try:
                        code = process.wait(timeout=0.5)
                    except subprocess.TimeoutExpired:
                        continue
                    raise SystemExit(f"{script} exited with status {code}")
        finally:
            for process in children:
                if process.poll() is None:
                    process.terminate()
            for process in children:
                try:
                    process.wait(timeout=60)
                except subprocess.TimeoutExpired:
                    process.kill()
                    process.wait()
            state.seek(0)
            state.truncate()


if __name__ == "__main__":
    main()
