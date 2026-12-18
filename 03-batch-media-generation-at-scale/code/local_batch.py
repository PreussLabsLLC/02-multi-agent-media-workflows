"""Persistent local batch controller. Submission is durable, wait_for_jobs drains the queue."""

import asyncio
import fcntl
import json
import math
import os
import select
import subprocess
import sys
import time
from contextlib import contextmanager
from datetime import UTC, datetime
from pathlib import Path

from local_batch_store import CODE, checkpoint, digest, prepare, read, request, safe, save
from local_config import HF_HOME, JUDGE_MODEL, JUDGE_MAX_TOKENS, SANA_MODEL

RATE = 0.97


class Stop(Exception):
    """An intentional stop, never an automatic retry."""


def configuration(mock, seed, delay):
    config = dict(
        mock=mock,
        size=32 if mock else 1024,
        seed=seed,
        steps=20,
        guidance=4.5,
        negative="",
        version=1,
        model="mock" if mock else SANA_MODEL,
        precision="float16",
        device="cpu" if mock else "mps",
        delay=delay,
    )
    if not mock:
        hub = Path(os.getenv("HF_HUB_CACHE", Path(HF_HOME) / "hub"))
        repo = hub / ("models--" + SANA_MODEL.replace("/", "--"))
        revision = safe((repo / "refs/main").read_text().strip())
        snapshot = repo / "snapshots" / revision
        if not (snapshot / "model_index.json").is_file():
            raise FileNotFoundError(snapshot)
        config.update(snapshot=str(snapshot), revision=revision)
    return config


class LocalBatch:
    def __init__(
        self,
        run_id,
        rows,
        *,
        root=CODE / "runs/local",
        mock=True,
        seed=7,
        delay=0,
        budget=3.0,
        minutes=180,
        floor=0,
        retries=2,
        judge=JUDGE_MODEL,
        review_tokens=None,
        review_timeout=90,
        review_retry_delay=60,
    ):
        if not (
            all(math.isfinite(x) and x > 0 for x in (budget, minutes))
            and 0 <= floor <= 1
            and isinstance(retries, int)
            and retries >= 0
        ):
            raise ValueError("Invalid run limits")
        if not mock and budget < RATE * (207.21 + 16.27) / 3600:
            raise ValueError("Budget below the projected cost of a cold SANA load and one image")
        self.folder = Path(root).resolve() / safe(run_id)
        self.folder.mkdir(parents=True, exist_ok=True)
        self.path = self.folder / "queue.json"
        self.process = None
        self.config = configuration(mock, seed, delay)
        self.limits = dict(budget=budget, minutes=minutes, floor=floor, retries=retries)
        self.judge = "mock" if mock else judge
        self.review_tokens = min(JUDGE_MAX_TOKENS, 512) if review_tokens is None else review_tokens
        if not isinstance(self.review_tokens, int) or self.review_tokens < 1:
            raise ValueError("Supply a positive review token limit")
        if not math.isfinite(review_timeout) or review_timeout <= 0:
            raise ValueError("Supply a positive per-picture review timeout")
        self.review_timeout = review_timeout
        if not math.isfinite(review_retry_delay) or review_retry_delay < 0:
            raise ValueError("Supply a nonnegative review retry delay")
        self.review_retry_delay = review_retry_delay
        manifest = dict(config=self.config, orders=rows, limits=self.limits, judge=self.judge)
        with self.lock():
            path = self.folder / "manifest.json"
            if path.exists() and read(path) != manifest:
                raise ValueError("Inputs or settings changed. Choose a new run ID.")
            if not path.exists():
                prepare(self.folder, rows)
                save(path, manifest)
            if not self.path.exists():
                save(
                    self.path,
                    dict(
                        jobs=[],
                        attempts=[],
                        reviews={},
                        evaluation=[],
                        before={},
                        skipped=[],
                        outcome="pending",
                    ),
                )
        self.rows = {r["id"]: r for r in read(path)["orders"]}
        self.manifest_id = digest(manifest)

    def check_inputs(self):
        current = dict(
            config=self.config,
            orders=list(self.rows.values()),
            limits=self.limits,
            judge=self.judge,
        )
        if (
            digest(current) != self.manifest_id
            or digest(read(self.folder / "manifest.json")) != self.manifest_id
        ):
            raise ValueError("Run inputs changed after reservation")

    @contextmanager
    def lock(self):
        with (self.folder / "controller.lock").open("a") as lock:
            fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
            self.lock_fd = lock.fileno()
            yield

    def persist(self):
        self.state["updated"] = time.time()
        save(self.path, self.state)

    def submit(self, label, children):
        safe(label)
        ids = [r["id"] for r in children]
        if not ids or len(set(ids)) != len(ids) or any(self.rows[r["id"]] != r for r in children):
            raise ValueError("Use distinct orders from this manifest")
        with self.lock():
            self.check_inputs()
            self.state = read(self.path)
            for job in self.state["jobs"]:
                if job["id"] == label:
                    if ids != job["ids"]:
                        raise ValueError("Job already submitted with different orders")
                    return label
                if set(ids).intersection(job["ids"]):
                    raise ValueError("Overlapping shards. Resume the existing job instead.")
            if self.state["outcome"] not in ("pending", "queue_completed", "awaiting_review"):
                raise ValueError("This run has stopped. Use a fresh name.")
            self.state.setdefault("submitted", time.time())
            self.state["jobs"].append(
                dict(id=label, ids=ids, state="QUEUED", queued_at=time.time())
            )
            self.state["outcome"] = "pending"
            self.persist()
        return label

    def status(self):
        return {job["id"]: job["state"] for job in read(self.path)["jobs"]}

    def cancel(self, label):
        states = self.status()
        if label not in states:
            raise KeyError(label)
        if states[label] in ("COMPLETED", "CANCELLED", "FAILED"):
            return
        save(self.folder / f"cancel-{safe(label)}.json", True)

    def artifact(self, key):
        return checkpoint(self.folder, request(self.rows[key], self.config))

    def fingerprints(self):
        return {key: item["sha256"] for key in self.rows if (item := self.artifact(key))}

    def spent(self):
        return sum(x["seconds"] for x in self.state["attempts"] + self.state["evaluation"])

    def remaining(self):
        # Generation and review receipts include failures, but exclude idle gaps.
        deadline = self.limits["minutes"] * 60 - self.spent()
        allocation = self.limits["budget"] * 3600 / RATE - self.spent()
        if deadline <= 0:
            raise Stop("job_timeout")
        if allocation <= 0:
            raise Stop("budget_limit")
        return min(deadline, allocation)

    def guard(self, job, attempt):
        attempt["seconds"] = time.time() - attempt["start"]
        self.remaining()
        if (self.folder / f"cancel-{job['id']}.json").exists():
            raise Stop("cancelled")

    def receive(self, job, attempt):
        while True:
            self.guard(job, attempt)
            if time.time() - self.state["updated"] > 5:
                self.persist()
            if select.select([self.process.stdout], [], [], 0.1)[0]:
                line = self.process.stdout.readline()
                if not line:
                    raise ChildProcessError(f"Worker exited ({self.process.wait()})")
                reply = json.loads(line)
                if "error" in reply:
                    raise RuntimeError(reply["error"])
                return reply

    def close(self, force=False):
        proc, self.process = self.process, None
        if proc is None:
            return
        if force and proc.poll() is None:
            proc.kill()
        proc.stdin.close()
        try:
            proc.wait(timeout=30)
        except subprocess.TimeoutExpired:
            proc.kill()
            proc.wait()
        proc.stdout.close()

    def launch(self, job, attempt):
        with (self.folder / "worker.log").open("a") as log:
            self.process = subprocess.Popen(
                [sys.executable, "-u", str(CODE / "local_batch_worker.py"), str(self.folder)],
                stdin=subprocess.PIPE,
                stdout=subprocess.PIPE,
                stderr=log,
                text=True,
                pass_fds=(self.lock_fd,),
            )
        attempt["pid"] = self.process.pid
        self.persist()
        try:
            hello = self.receive(job, attempt)
            if not hello.get("ready"):
                raise RuntimeError("Missing worker handshake")
            attempt["model_load_s"] = hello["model_load_s"]
            attempt["memory_wait_s"] = hello.get("memory_wait_s", 0)
        finally:
            attempt["load_s"] = time.time() - attempt["start"]

    def interrupt(self, attempt, key=None):
        before = {
            k: self.artifact(k)["sha256"] for k in attempt["assigned"] if k in attempt["drawn"]
        }
        self.state.update(
            before=before,
            interrupted_at=time.time(),
            interrupted_attempt=attempt["id"],
            interrupted_job=attempt["job"],
        )
        save(self.folder / "before-resume.json", before)
        self.persist()
        self.process.kill()
        self.process.wait()
        raise ChildProcessError(f"Injected worker termination during {key or 'checkpoint'}")

    def execute(self, job, pending, attempt, interrupt_after, mid_draw):
        self.guard(job, attempt)
        if self.process is None:
            self.launch(job, attempt)
        attempt["pid"] = self.process.pid
        for key in pending:
            self.guard(job, attempt)
            inject = (
                interrupt_after is not None
                and "interrupted_attempt" not in self.state
                and len(attempt["drawn"]) == interrupt_after
            )
            if inject and not mid_draw:
                self.interrupt(attempt)
            attempt.update(current=key, draw_start=time.time())
            self.persist()
            req = request(self.rows[key], self.config)
            self.process.stdin.write(json.dumps([req, attempt["id"], bool(inject)]) + "\n")
            self.process.stdin.flush()
            if inject:
                self.receive(job, attempt)
                time.sleep(0.01)
                self.interrupt(attempt, key)
            receipt = self.receive(job, attempt)["receipt"]
            if self.artifact(key) != receipt:
                raise RuntimeError(f"Invalid checkpoint for {key}")
            attempt["drawn"][key] = receipt["inference_s"]
            attempt.pop("current")
            self.persist()

    def finish(self, attempt, state, error=None, end=None):
        attempt.update(state=state, end=end or time.time())
        attempt["seconds"] = attempt["end"] - attempt["start"]
        if error:
            attempt["error"] = str(error)
        key = attempt.get("current")
        if key:
            item = self.artifact(key)
            if item and item["attempt"] == attempt["id"]:
                attempt["drawn"][key] = item["inference_s"]
            else:
                attempt["lost_s"] = max(0, attempt["end"] - attempt["draw_start"])
        self.persist()

        def iso(t):
            return datetime.fromtimestamp(t, UTC).isoformat()

        save(
            self.folder / "attempts" / str(attempt["id"]) / "metrics_batch.json",
            {
                "started_at": iso(attempt["start"]),
                "finished_at": iso(attempt["end"]),
                "steps": {
                    "illustration": {
                        "load_s": attempt.get("model_load_s", 0),
                        "latency_s": attempt["drawn"],
                    }
                },
            },
        )

    def drain(self, job, interrupt_after, mid_draw):
        history = [a for a in self.state["attempts"] if a["job"] == job["id"]]
        if history and history[-1]["state"] == "RUNNING":
            # The inherited controller lock prevents takeover while an orphan still writes.
            stale = history[-1]
            end = self.state["updated"]
            if stale.get("current"):
                png = self.folder / "cards" / stale["current"] / "illustration.png"
                if png.exists():
                    end = max(end, png.stat().st_mtime)
            self.finish(stale, "FAILED", "controller disconnected (time lower bound)", end=end)
        if job["state"] == "CANCELLED" or (self.folder / f"cancel-{job['id']}.json").exists():
            job["state"] = "CANCELLED"
            raise Stop("cancelled")
        while True:
            pending = [k for k in job["ids"] if not self.artifact(k)]
            if not pending:
                if job["state"] == "COMPLETED":
                    return
                job["state"] = "COMPLETED"
                self.persist()
                return
            if sum(a["state"] in ("FAILED", "ERROR") for a in history) > self.limits["retries"]:
                job["state"] = "FAILED"
                raise Stop("retry_limit")
            self.remaining()
            self.state["skipped"] = sorted(
                set(self.state["skipped"]) | (set(job["ids"]) - set(pending))
            )
            job["state"] = "RUNNING"
            attempt = dict(
                id=len(self.state["attempts"]) + 1,
                job=job["id"],
                start=time.time(),
                state="RUNNING",
                seconds=0,
                drawn={},
                assigned=pending,
            )
            history.append(attempt)
            self.state["attempts"].append(attempt)
            self.persist()
            try:
                self.execute(job, pending, attempt, interrupt_after, mid_draw)
            except Stop as exc:
                job["state"] = "CANCELLED"
                self.close(force=str(exc) != "cancelled")
                self.finish(attempt, "CANCELLED", exc)
                raise
            except (RuntimeError, OSError) as exc:
                self.close(force=True)
                if isinstance(exc, ChildProcessError) and "interrupted_attempt" not in self.state:
                    before = {k: item["sha256"] for k in job["ids"] if (item := self.artifact(k))}
                    self.state.update(
                        before=before,
                        interrupted_at=time.time(),
                        interrupted_attempt=attempt["id"],
                        interrupted_job=job["id"],
                    )
                    save(self.folder / "before-resume.json", before)
                self.finish(
                    attempt, "FAILED" if isinstance(exc, ChildProcessError) else "ERROR", exc
                )
            else:
                self.finish(attempt, "COMPLETED")
                job["state"] = "COMPLETED"
                self.persist()
                return

    def needs_review(self, key):
        receipt = self.state["reviews"].get(key) or self.state.get("exhausted", {}).get(key, {})
        return (
            receipt.get("image_sha256") != self.artifact(key)["sha256"]
            or receipt.get("review_tokens") != self.review_tokens
        )

    def wait_for_jobs(self, *, interrupt_after=None, mid_draw=False, pause_for_review=False):
        """Drain all submitted jobs, or pause after a checkpoint for supervised review."""
        with self.lock():
            self.check_inputs()
            self.state = read(self.path)
            if not self.state["jobs"]:
                raise ValueError("Submit at least one job")
            if interrupt_after is not None and not 0 < interrupt_after < len(
                self.state["jobs"][0]["ids"]
            ):
                raise ValueError("Choose an interruption inside the first shard")
            if self.state["outcome"] not in ("pending", "queue_completed", "awaiting_review"):
                return self.status()
            previous = digest(self.state)
            try:
                for job in self.state["jobs"]:
                    self.drain(job, interrupt_after, mid_draw)
                    if pause_for_review and any(
                        self.needs_review(k)
                        for k in job["ids"]
                    ):
                        self.state["outcome"] = "awaiting_review"
                        break
                else:
                    self.state["outcome"] = "queue_completed"
            except Stop as exc:
                self.state["outcome"] = str(exc)
            finally:
                self.close()
                if digest(self.state) != previous:
                    self.persist()
            self.report()
            return self.status()

    def report(self):
        from local_batch_metrics import summarize

        state = read(self.path)
        if not state["jobs"]:
            raise ValueError("Submit at least one job")
        return summarize(self, state)

    async def evaluate(self, *, brief=None, reviewer=None):
        """Review durable outputs serially with SANA released. Cache by evidence and rubric."""
        from httpx import TimeoutException
        from openai import APITimeoutError

        from batch_costs import picture_brief
        from module2 import Review, review_once
        from local_agent_utils import image_judge_for

        instructions = (
            "Check only the required objects and forbidden elements. Respond with JSON. "
            "PASS if compliant, otherwise RETRY. On PASS use problems=[] and fix=''. "
            "Otherwise give short problems and a one-sentence fix."
        )
        settings = {
            "temperature": 0.2,
            "max_tokens": self.review_tokens,
            "extra_body": {"think": False},
        }

        with self.lock():
            self.check_inputs()
            self.state = read(self.path)
            previous = json.dumps(self.state, sort_keys=True)
            # Legacy controllers stopped the entire queue on one exhausted review.
            if self.state["outcome"] == "review_retry_limit":
                self.state["outcome"] = (
                    "queue_completed" if all(j["state"] == "COMPLETED" for j in self.state["jobs"])
                    else "awaiting_review"
                )
            # Older runs could expire between reviews while the notebook was idle.
            if (
                self.state["outcome"] == "job_timeout"
                and self.state["jobs"]
                and all(job["state"] == "COMPLETED" for job in self.state["jobs"])
                and self.spent() < self.limits["minutes"] * 60
                and self.spent() < self.limits["budget"] * 3600 / RATE
            ):
                self.state["outcome"] = "queue_completed"
            if self.state["outcome"] in (
                "budget_limit",
                "job_timeout",
                "acceptance_rate_below_minimum",
            ):
                return self.report()
            judge = None
            valid = self.fingerprints()
            reviews = self.state["reviews"]
            exhausted = self.state.setdefault("exhausted", {})
            for key in set(reviews) - valid.keys():
                reviews.pop(key)
            try:
                for key, sha in valid.items():
                    text = (brief or picture_brief)(self.rows[key])
                    identity = digest(
                        [
                            sha,
                            text,
                            self.judge,
                            settings,
                            instructions,
                            Review.model_json_schema(),
                        ]
                    )
                    cache = self.folder / "reviews" / key / f"{identity}.json"
                    if exhausted.get(key, {}).get("identity") != identity or cache.exists():
                        exhausted.pop(key, None)
                    if cache.exists():
                        reviews[key] = read(cache)
                        continue
                    reviews.pop(key, None)
                    while True:
                        available = self.remaining()
                        previous_errors = sum(
                            e.get("identity") == identity and "error" in e
                            for e in self.state["evaluation"]
                        )
                        if previous_errors > self.limits["retries"]:
                            exhausted[key] = dict(
                                identity=identity, image_sha256=sha, review_tokens=self.review_tokens
                            )
                            print(f"Skipping {key} after {previous_errors} failed attempts.", flush=True)
                            break
                        event = dict(id=key, identity=identity)
                        start = time.monotonic()
                        try:
                            async with asyncio.timeout(min(available, self.review_timeout)):
                                data = (self.folder / "cards" / key / "illustration.png").read_bytes()
                                if reviewer:
                                    result = await reviewer(text, data)
                                elif self.config["mock"]:
                                    result = dict(verdict="PASS", reasons=[], fix="")
                                else:
                                    if judge is None:
                                        judge = image_judge_for(Review, instructions, self.judge)
                                        judge.model_settings = settings
                                    result = await review_once(
                                        judge, text, data, cache.with_suffix(".jsonl")
                                    )
                                reviews[key] = dict(
                                    **result,
                                    image_sha256=sha,
                                    identity=identity,
                                    review_tokens=self.review_tokens,
                                )
                                save(cache, reviews[key])
                        except (TimeoutError, APITimeoutError, TimeoutException) as exc:
                            event["error"] = repr(exc)
                            event["timed_out"] = True
                        except BaseException as exc:
                            event["error"] = repr(exc)
                            raise
                        finally:
                            event["seconds"] = time.monotonic() - start
                            self.state["evaluation"].append(event)
                            self.persist()
                            if "error" in event:
                                self.report()
                        self.remaining()
                        if not event.get("timed_out"):
                            break
                        if previous_errors >= self.limits["retries"]:
                            continue  # Record exhaustion at the top of the loop.
                        # The failed attempt is durable before sleeping. Keep the queue
                        # lock so another controller cannot start a duplicate review.
                        print(
                            f"Review of {key} timed out. Retry {previous_errors + 1}/"
                            f"{self.limits['retries']} in {self.review_retry_delay:g}s.",
                            flush=True,
                        )
                        await asyncio.sleep(self.review_retry_delay)
                if (
                    self.state["outcome"] in ("awaiting_review", "queue_completed")
                    and reviews
                    and sum(r["verdict"] == "PASS" for r in reviews.values()) / len(reviews)
                    < self.limits["floor"]
                ):
                    raise Stop("acceptance_rate_below_minimum")
            except Stop as exc:
                self.state["outcome"] = str(exc)
            if json.dumps(self.state, sort_keys=True) != previous:
                self.persist()
            return self.report()

    async def supervised(self, **kwargs):
        """Each submitted shard is a quality checkpoint, including a short final shard."""
        if read(self.path)["outcome"] == "review_retry_limit":
            await self.evaluate()
        while True:
            await asyncio.to_thread(self.wait_for_jobs, pause_for_review=True, **kwargs)
            if read(self.path)["outcome"] != "awaiting_review":
                return self.report()
            report = await self.evaluate()
            if report["outcome"] != "awaiting_review":
                return report
