import asyncio
import os
import shutil
import tempfile
import threading
import time
import unittest
from pathlib import Path
from unittest.mock import AsyncMock, patch

from local_batch import RATE, LocalBatch
from local_batch_store import CODE, checkpoint, orders, read, request, safe, save


class BatchTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        self.rows = orders()[:3]

    def batch(self, **kwargs):
        return LocalBatch("run", self.rows, root=self.root, **kwargs)

    def test_recovery(self):
        self.rows = orders()
        b = self.batch()
        b.submit("first", self.rows)
        b.wait_for_jobs(interrupt_after=5)
        report = self.batch().report()
        self.assertEqual([a["state"] for a in report["attempts"]], ["FAILED", "COMPLETED"])
        self.assertEqual(report["completed_records"], 25)
        self.assertEqual(len(report["completed_before_interruption"]), 5)
        self.assertEqual(report["generated_on_resume"], [r["id"] for r in self.rows[5:]])
        self.assertEqual(report["changed_originals"], [])
        self.assertEqual(report["regenerated_count"], 0)
        self.assertEqual(report["worker_starts"], 2)
        self.assertAlmostEqual(
            report["total_cost_usd"], report["allocated_seconds"] * RATE / 3600, 6
        )

    def test_mid_draw(self):
        b = self.batch(delay=0.08)
        b.submit("a", self.rows)
        b.wait_for_jobs(interrupt_after=1, mid_draw=True)
        r = b.report()
        self.assertEqual(r["completed_records"], 3)
        self.assertGreater(r["interrupted_execution_seconds"], 0)
        self.assertEqual(r["generated_on_resume"], ["k02", "k03"])

    def test_homework(self):
        self.rows = orders(True)
        self.assertEqual(len(self.rows), 200)
        b = self.batch()
        for i in range(0, 200, 25):
            b.submit(str(i), self.rows[i : i + 25])
        b = self.batch()
        self.assertEqual(set(b.status().values()), {"QUEUED"})
        b.wait_for_jobs()
        r = b.report()
        self.assertEqual(
            (r["completed_records"], r["worker_starts"], r["peak_parallel_jobs"]), (200, 1, 1)
        )
        self.assertEqual(r["execution_attempts"], 8)

    def test_duplicate_and_repair(self):
        b = self.batch()
        for _ in range(2):
            b.submit("a", self.rows)
            b.wait_for_jobs()
        self.assertEqual(b.report()["execution_attempts"], 1)
        with self.assertRaises(ValueError):
            b.submit("b", self.rows)
        with self.assertRaises(ValueError):
            self.batch(seed=9)
        req = request(self.rows[0], b.config)
        for field in ("seed", "prompt", "model", "steps"):
            self.assertIsNone(checkpoint(b.folder, {**req, field: "different"}))
        (b.folder / "cards/k02/illustration.png").write_bytes(b"broken")
        self.batch().wait_for_jobs()
        self.assertEqual(b.report()["attempts"][-1]["assigned"], ["k02"])

    def test_submission_guard(self):
        b = self.batch()
        b.submit("a", self.rows)
        b.rows["k01"]["prompt"] = "changed"
        with self.assertRaises(ValueError):
            b.wait_for_jobs()
        with self.assertRaises(ValueError):
            LocalBatch("budget", self.rows, root=self.root, mock=False, budget=0.01)
        with self.assertRaises(ValueError):
            LocalBatch("../escaped", self.rows, root=self.root)
        with self.assertRaises(ValueError):
            self.batch(review_tokens=-1)

    def test_limits(self):
        b = self.batch(minutes=0.00001)
        b.submit("a", self.rows)
        time.sleep(0.01)
        b.wait_for_jobs()
        self.assertEqual(b.report()["outcome"], "job_timeout")

    def test_idle_review_recovery(self):
        b = self.batch(minutes=10)
        b.submit("a", self.rows)
        state = read(b.path)
        state["submitted"] -= 86400
        save(b.path, state)
        b.wait_for_jobs()
        self.assertEqual(b.report()["completed_records"], 3)
        asyncio.run(b.evaluate())
        state = read(b.path)
        state["outcome"] = "job_timeout"
        state["reviews"].pop("k03")
        for cache in (b.folder / "reviews/k03").glob("*.json"):
            cache.unlink()
        state["evaluation"][-1]["error"] = "TimeoutError()"
        save(b.path, state)
        report = asyncio.run(self.batch(minutes=10, review_timeout=300).evaluate())
        self.assertEqual(report["outcome"], "queue_completed")
        self.assertEqual(report["reviewed_illustrations"], 3)
        self.assertGreater(report["actual_wall_min"], 1440)
        self.assertLess(report["active_minutes"], 10)
        after = read(b.path)
        self.assertEqual(after["attempts"], state["attempts"])
        self.assertEqual(len(after["evaluation"]), 4)
        after["evaluation"][-1]["seconds"] = 601
        after["outcome"] = "job_timeout"
        save(b.path, after)
        self.assertEqual(asyncio.run(b.evaluate())["outcome"], "job_timeout")

    def test_budget(self):
        b = self.batch(budget=0.0000001)
        b.submit("a", self.rows)
        b.wait_for_jobs()
        self.assertEqual(b.report()["outcome"], "budget_limit")

    def test_cancel(self):
        b = self.batch(delay=0.2)
        b.submit("a", self.rows)
        timer = threading.Timer(0.1, b.cancel, ["a"])
        timer.start()
        b.wait_for_jobs()
        timer.join()
        self.assertEqual(b.status()["a"], "CANCELLED")
        self.assertEqual(b.report()["retry_count"], 0)

    def test_bounded_errors(self):
        b = self.batch()
        b.submit("a", self.rows)
        with patch.object(b, "launch", side_effect=OSError("load failed")):
            b.wait_for_jobs()
        self.assertEqual(b.report()["execution_attempts"], 3)
        self.assertEqual(b.report()["outcome"], "retry_limit")

    def test_judge_cache(self):
        b = self.batch()
        b.submit("a", self.rows)
        b.wait_for_jobs()
        judge = AsyncMock(return_value={"verdict": "PASS"})
        for _ in range(2):
            asyncio.run(self.batch().evaluate(reviewer=judge))
        self.assertEqual(judge.await_count, 3)
        asyncio.run(b.evaluate(brief=lambda row: "changed", reviewer=judge))
        self.assertEqual(judge.await_count, 6)

    def test_cached_review_settings(self):
        b = self.batch()
        b.submit("a", self.rows)
        asyncio.run(b.supervised())
        self.assertEqual(len(read(b.path)["evaluation"]), 3)
        asyncio.run(self.batch(review_tokens=128).supervised())
        self.assertEqual(len(read(b.path)["evaluation"]), 6)
        self.assertEqual(len(read(b.path)["attempts"]), 1)

    def test_floor(self):
        b = self.batch(floor=0.7)
        b.submit("a", self.rows[:1])
        b.submit("b", self.rows[1:])
        b.wait_for_jobs(pause_for_review=True)
        asyncio.run(b.evaluate(reviewer=AsyncMock(return_value={"verdict": "RETRY"})))
        b.wait_for_jobs()
        self.assertEqual(b.report()["outcome"], "acceptance_rate_below_minimum")
        self.assertEqual(b.report()["completed_records"], 1)

    def test_reopen_after_controller_loss(self):
        b = self.batch()
        b.submit("a", self.rows)
        b.wait_for_jobs()
        state = read(b.path)
        state["attempts"][0]["state"] = "RUNNING"
        state["jobs"][0]["state"] = "RUNNING"
        state["outcome"] = "pending"
        save(b.path, state)
        b = self.batch()
        b.wait_for_jobs()
        r = b.report()
        self.assertEqual(r["attempts"][0]["state"], "FAILED")
        self.assertEqual(r["job_states"]["a"], "COMPLETED")
        self.assertEqual(r["execution_attempts"], 1)

    def test_supervision_and_replay(self):
        b = self.batch()
        b.submit("a", self.rows[:2])
        b.submit("b", self.rows[2:])
        r = asyncio.run(b.supervised())
        self.assertEqual(r["reviewed_illustrations"], 3)
        self.assertEqual(r["worker_starts"], 2)
        self.assertEqual(asyncio.run(self.batch().supervised()), r)

    def test_review_timeout(self):
        b = self.batch(review_timeout=0.01, retries=0)
        b.submit("a", self.rows)
        b.wait_for_jobs()

        async def slow(text, image):
            await asyncio.sleep(1)

        self.assertEqual(asyncio.run(b.evaluate(reviewer=slow))["outcome"], "reviews_incomplete")
        self.assertIn("error", read(b.path)["evaluation"][0])
        self.assertEqual(asyncio.run(b.evaluate(reviewer=slow))["outcome"], "reviews_incomplete")

    def test_auto_retry_only_timed_out_review(self):
        b = self.batch()
        b.submit("a", self.rows)
        b.wait_for_jobs()
        ok = {"verdict": "PASS"}
        judge = AsyncMock(side_effect=[ok, TimeoutError(), ok, ok])
        with patch("local_batch.asyncio.sleep", new_callable=AsyncMock) as wait:
            report = asyncio.run(b.evaluate(reviewer=judge))
        wait.assert_awaited_once_with(60)
        events = read(b.path)["evaluation"]
        self.assertEqual([e["id"] for e in events], ["k01", "k02", "k02", "k03"])
        self.assertTrue(events[1]["timed_out"])
        self.assertEqual(report["review_timeouts"], 1)
        self.assertEqual(report["reviewed_illustrations"], 3)
        self.assertEqual(report["evaluation_seconds"], sum(e["seconds"] for e in events))

    def test_review_retry_cap(self):
        b = self.batch(review_retry_delay=0)
        b.submit("a", self.rows)
        b.wait_for_jobs()
        judge = AsyncMock(side_effect=TimeoutError())
        report = asyncio.run(b.evaluate(reviewer=judge))
        self.assertEqual(report["outcome"], "reviews_incomplete")
        self.assertEqual(judge.await_count, 9)
        self.assertEqual(report["skipped_review_ids"], ["k01", "k02", "k03"])

    def test_resume_legacy_exhausted_review(self):
        b = self.batch(retries=0)
        b.submit("a", self.rows)
        b.wait_for_jobs()
        judge = AsyncMock(side_effect=[TimeoutError(), RuntimeError("stop")])
        with self.assertRaises(RuntimeError):
            asyncio.run(b.evaluate(reviewer=judge))
        state = read(b.path)
        state["evaluation"] = state["evaluation"][:1]
        state.pop("exhausted", None)
        state["outcome"] = "review_retry_limit"
        save(b.path, state)
        judge = AsyncMock(return_value={"verdict": "PASS"})
        for _ in range(2):
            r = asyncio.run(b.evaluate(reviewer=judge))
            self.assertEqual(r["skipped_review_ids"], ["k01"])
            self.assertEqual(r["reviewed_illustrations"], 2)
            self.assertEqual(judge.await_count, 2)

    def test_review_failure_resumes(self):
        b = self.batch()
        b.submit("a", self.rows)
        b.wait_for_jobs()
        judge = AsyncMock(side_effect=[{"verdict": "PASS"}, RuntimeError("disconnected")])
        with self.assertRaises(RuntimeError):
            asyncio.run(b.evaluate(reviewer=judge))
        judge = AsyncMock(return_value={"verdict": "RETRY"})
        r = asyncio.run(self.batch().evaluate(reviewer=judge))
        self.assertEqual(judge.await_count, 2)
        self.assertEqual(r["accepted_illustrations"], 1)


@unittest.skipUnless(os.getenv("LIVE_M3_JUDGE") == "1", "requires saved SANA outputs and Ollama")
class LiveReviewTest(unittest.TestCase):
    def test_review_and_replay(self):
        # Give evaluation a separate deadline, leaving the source run and its timings intact.
        source = CODE / "runs/local" / safe(os.environ["M3_RUN_ID"])
        rows = orders()[:2]
        with tempfile.TemporaryDirectory() as tmp:
            b = LocalBatch("review", rows, mock=False, root=tmp)
            for row in rows:
                key = row["id"]
                for name in ("illustration.png", "generation.json"):
                    path = Path("cards") / key / name
                    shutil.copyfile(source / path, b.folder / path)
                self.assertIsNotNone(b.artifact(key))
            b.submit("saved", rows)
            b.wait_for_jobs()
            self.assertEqual(b.report()["worker_starts"], 0)
            report = asyncio.run(b.evaluate())
            print("Review seconds", report["evaluation_seconds"])
            for row in report["results"]:
                print(row["id"], row["verdict"])
                self.assertIn(row["verdict"], {"PASS", "RETRY"})
            self.assertEqual(report, asyncio.run(b.evaluate()))


@unittest.skipUnless(os.getenv("LIVE_M3_RECOVERY") == "1", "requires real SANA on MPS")
class LiveRecoveryTest(unittest.TestCase):
    def test_recovery(self):
        rows = orders()
        batch = LocalBatch(os.environ["M3_RUN_ID"], rows, mock=False, minutes=60, budget=1.0)
        batch.submit("first", rows)
        batch.wait_for_jobs(interrupt_after=5)
        r = batch.report()
        print(batch.folder / "summary.json")
        print({k: v for k, v in r.items() if k not in ("results", "attempts")})
        self.assertEqual(r["completed_records"], 25)
        self.assertEqual(r["changed_originals"], [])
        self.assertEqual(r["regenerated_count"], 0)
        self.assertEqual(r["execution_attempts"], 2)
        self.assertEqual(len(r["completed_before_interruption"]), 5)
        self.assertEqual(set(r["generated_on_resume"]), {x["id"] for x in rows[5:]})
        self.assertEqual(r["worker_starts"], 2)
        self.assertEqual(r["peak_parallel_jobs"], 1)


if __name__ == "__main__":
    unittest.main()
