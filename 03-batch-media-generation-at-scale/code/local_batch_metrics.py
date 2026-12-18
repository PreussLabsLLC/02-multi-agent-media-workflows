"""Keep attempt costs distinct from unique order outcomes."""

from local_batch_store import save


def summarize(batch, state):
    from local_batch import RATE

    attempts = state["attempts"]
    valid = batch.fingerprints()
    before = state["before"]
    resumed = {
        k
        for a in attempts
        if a["id"] > state.get("interrupted_attempt", len(attempts))
        if a["job"] == state.get("interrupted_job")
        for k in a["drawn"]
    }
    changed = [k for k, sha in before.items() if valid.get(k) != sha]
    reviews = {
        k: r for k, r in state["reviews"].items() if k in valid and r["image_sha256"] == valid[k]
    }
    skipped_reviews = sorted(
        k for k, item in state.get("exhausted", {}).items()
        if k not in reviews and valid.get(k) == item["image_sha256"]
    )
    accepted = sum(r["verdict"] == "PASS" for r in reviews.values())
    generation = sum(a["seconds"] for a in attempts)
    evaluation = sum(e["seconds"] for e in state["evaluation"])
    total = (generation + evaluation) * RATE / 3600
    interrupted = [a for a in attempts if a["state"] in ("ERROR", "FAILED")]
    recovery = sum(
        max(0, b["start"] + b.get("load_s", 0) - a["end"])
        for a, b in zip(attempts, attempts[1:])
        if a in interrupted and b["job"] == a["job"]
    )
    draws = [key for a in attempts for key in a["drawn"]]
    starts = sum("load_s" in a for a in attempts)
    records = [
        dict(
            id=k,
            status="completed" if k in valid else "unfinished",
            image=f"cards/{k}/illustration.png" if k in valid else None,
            sha256=valid.get(k),
            verdict=reviews.get(k, {}).get("verdict"),
        )
        for k in batch.rows
    ]
    # A worker from before these separate timers existed can only report combined startup.
    startup = [a for a in attempts if "load_s" in a]

    def measured(field):
        if any(field not in a for a in startup):
            return None
        return sum(a[field] for a in startup)

    report = dict(
        run_id=batch.folder.name,
        limits=batch.limits,
        results=records,
        worker_restarts=max(0, starts - 1),
        regenerated_artifacts=len(draws) - len(set(draws)),
        cost_basis="Local allocation for worker attempts and reviews, including failed attempts",
        execution_backend="mock" if batch.config["mock"] else "local-mps",
        model_id=batch.config["model"],
        judge_model=batch.judge,
        records=len(batch.rows),
        completed_records=len(valid),
        outcome="reviews_incomplete" if skipped_reviews and state["outcome"] == "queue_completed"
        else state["outcome"],
        skipped_review_ids=skipped_reviews,
        job_ids=[j["id"] for j in state["jobs"]],
        job_states={j["id"]: j["state"] for j in state["jobs"]},
        peak_parallel_jobs=int(any("pid" in a for a in attempts)),
        active_minutes=(generation + evaluation) / 60,
        actual_wall_min=(state["updated"] - state["submitted"]) / 60,
        total_cost_usd=round(total, 6),
        allocated_hourly_rate_usd=RATE,
        accepted_illustrations=accepted,
        reviewed_illustrations=len(reviews),
        review_timeouts=sum(
            bool(e.get("timed_out") or e.get("error", "").startswith("TimeoutError("))
            for e in state["evaluation"]
        ),
        acceptance_rate=accepted / len(reviews) if reviews else None,
        cost_per_accepted_usd=total / accepted if accepted else None,
        completed_before_interruption=sorted(before),
        generated_on_resume=sorted(resumed),
        regenerated_count=len(set(before) & resumed),
        changed_originals=changed,
        skipped_existing=len(state["skipped"]),
        execution_attempts=len(attempts),
        retry_count=len(attempts) - len({a["job"] for a in attempts}),
        model_load_seconds=measured("model_load_s"),
        worker_startup_including_load_seconds=sum(a.get("load_s", 0) for a in attempts),
        queue_wait_seconds={
            j["id"]: round(a["start"] - j["queued_at"], 4)
            for j in state["jobs"]
            if "queued_at" in j
            if (a := next((x for x in attempts if x["job"] == j["id"]), None))
        },
        worker_starts=starts,
        memory_wait_seconds=measured("memory_wait_s"),
        active_inference_seconds=sum(sum(a["drawn"].values()) for a in attempts),
        interrupted_execution_seconds=sum(a.get("lost_s", 0) for a in attempts),
        failed_attempt_seconds=sum(a["seconds"] for a in interrupted),
        recovery_seconds=recovery,
        evaluation_seconds=evaluation,
        allocated_seconds=generation + evaluation,
        missing_ids=sorted(set(batch.rows) - valid.keys()),
        attempts=attempts,
    )
    save(batch.folder / "summary.json", report)
    return report
