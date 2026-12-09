"""Exercise the real Homework 2 tool cells and local model services."""

import argparse
import asyncio
import json
import math
import socket
from pathlib import Path
from types import SimpleNamespace

import imageio.v3 as iio
import requests
from PIL import Image
from pydantic_ai import ModelRetry
from pydantic_ai.exceptions import ModelHTTPError, UnexpectedModelBehavior

from gpu_utils import costs
from local_config import GPU_HOURLY_RATE, OLLAMA_API, SANA_URL, VIDEO_URL, VIDEO_PROFILES, VIDEO_PROFILE


def notebook(filename, *indices):
    path = Path(__file__).with_name(filename)
    cells = json.loads(path.read_text())["cells"]
    scope = {}
    for i in indices:
        code = compile("".join(cells[i]["source"]), f"{filename} cell {i}", "exec")
        exec(code, scope)
    return scope


def get(url):
    with requests.Session() as client:
        client.trust_env = False
        response = client.get(url, timeout=5)
        response.raise_for_status()
        return response.json()


def verify_idle(url, *, ollama_idle=True):
    state = get(url + "/status")
    assert not state["busy"] and not state["model_loaded"], state
    if ollama_idle:
        assert not get(OLLAMA_API + "/ps")["models"], "Ollama was still resident after diffusion"


async def main(args):
    if args.offline:
        try:
            with socket.create_connection(("1.1.1.1", 443), timeout=1):
                raise AssertionError("The external network is reachable")
        except PermissionError:
            print("External TCP denied by process network policy")

    for url in (SANA_URL, VIDEO_URL):
        print("Service:", get(url + "/status"))

    generated = await check_media_tools(args)
    await check_judge_and_video(args, generated)


async def check_media_tools(args):
    gpu = notebook("03-gpu-tools.ipynb", 3, 4, 6, 8, 11, 13, 15, 18, 29, 31, 33, 35)
    if args.full:
        endpoint_agent = gpu["media_agent"]
        try:
            await endpoint_agent.run(gpu["IDEA"], event_stream_handler=gpu["NamedCallback"](endpoint_agent))
            assert gpu["images"], "Agent did not invoke the Endpoint image tool"
        finally:
            gpu["stop_endpoints"]()
            gpu["delete_endpoints"]()

    job_agent = gpu["job_agent"]
    try:
        result = await job_agent.run(gpu["IDEA"], event_stream_handler=gpu["NamedCallback"](job_agent))
        paths = [path for path, _ in gpu["options"]]
        assert paths and result.output == paths, (result.output, paths)
        assert len(gpu["jobs"]) == 1, "Expected exactly one Job"
        job = gpu["jobs"][0]
        metrics = job.record["local"]["metrics"]
        assert len(metrics["latency_s"]) == len(paths)
        assert math.isclose(costs[-1]["usd"], metrics["active_s"] * GPU_HOURLY_RATE / 3600)
        for path in paths:
            with Image.open(path) as image:
                assert image.format == "PNG" and image.size == gpu["KEYFRAME_SIZE"]
                image.load()
        print("SANA batch metrics:", metrics, "USD:", costs[-1]["usd"])
        verify_idle(SANA_URL, ollama_idle=False)
        return paths
    finally:
        for job in gpu["jobs"]:
            if gpu["cancel_job"](job):
                job.wait()
            job.delete()


async def check_judge_and_video(args, generated=()):
    review = notebook("04-judge-loop.ipynb", 3, 4, 6, 8, 10, 14, 18, 25, 27, 29, 31, 33, 35, 37)
    cases, fixtures = review["CASES"], review["FIXTURES"]
    judge = review["image_judge"]
    trial = review["try_judge"]
    if args.full:
        instructions = review["IMAGE_JUDGE"].replace(
            "Must not show: people or faces, readable text or letters, logos or brand names",
            "Must not show: people or faces",
        )
        short = review["image_judge_for"](review["Review"], instructions)
        shortened = [await trial(short, name) for name in cases]
        for item in shortened:
            print("Short brief:", item)
        assert all(item["verdict"] != "error" for item in shortened)
    reviews = {}
    matches = 0
    repetitions = 5 if args.full else 1
    for name, reference in cases.items():
        for _ in range(repetitions):
            result = await review["judge"](judge, fixtures / name)
            reviews[name] = result.output
            matches += result.output.verdict == reference
            print("Full brief:", name, result.output.model_dump())
    print(f"Fixture matches: {matches}/{len(cases) * repetitions}")

    await check_video(review, reviews, generated)
    await check_replay(review, args.live_card)


async def check_video(review, reviews, generated):
    cases, fixtures = review["CASES"], review["FIXTURES"]
    judge = review["image_judge"]
    # Check replay retry and deduplication deterministically. These values
    # exercise tool state and have no bearing on the measured fixture results.
    retry_card = review["Card"](max_batches=2)
    ctx = SimpleNamespace(deps=retry_card)
    options = review["generate_keyframe_options"]
    first = options(ctx, ["A telescope on snow"])
    assert options(ctx, ["A telescope on snow"]) == first and len(retry_card.batches) == 1
    for name in first:
        retry_card.reviews[name] = review["Review"](
            verdict="RETRY", problems=["Test rejection"], fix="Remove people and text"
        )
        assert (await review["review_image"](ctx, name)).verdict == "RETRY"
        assert review["gate"](retry_card, name)
    second = options(ctx, ["A telescope on snow without people or text"])
    assert second and second != first and len(retry_card.batches) == 2
    assert isinstance(options(ctx, ["A third prompt"]), str)
    print("Replay retry, duplicate requests, and batch limit verified")

    # Exercise the tool refusal directly. Reference fixtures drive the inputs,
    # while the current local judge supplies the approval for real WAN inference.
    approved = next((name for name in cases if cases[name] == "PASS"
                     and reviews[name].verdict == "PASS"), None)
    assert approved, "The judge did not approve the positive fixture"
    rejected = next((name for name in cases if reviews[name].verdict == "RETRY"), None)
    assert rejected, "The judge did not reject any fixture"
    card = review["Card"](replay=False)
    card.batches[("fixtures",)] = [str(fixtures / name) for name in (approved, rejected)]
    card.reviews = {str(fixtures / name): reviews[name] for name in (approved, rejected)}
    before = get(VIDEO_URL + "/ai/v1/jobs")
    try:
        review["generate_video"](SimpleNamespace(deps=card), "Snow falls gently", str(fixtures / rejected))
    except ModelRetry:
        pass
    else:
        raise AssertionError("A rejected keyframe reached video generation")
    assert get(VIDEO_URL + "/ai/v1/jobs") == before
    source = str(fixtures / approved)
    motion = "Snow falls gently"
    if generated:
        generated_brief = (
            "Idea: Leo's birthday card, in an illustrated children's-book style.\n"
            "Must show: a red bicycle, a bow on the handlebars, grass and balloons.\n"
            "Must not show: people or faces, readable text or letters, logos or brand names"
        )
        candidate_judge = review["image_judge_for"](
            review["Review"], review["IMAGE_JUDGE"].replace(review["brief"], generated_brief)
        )
        card.batches[("Leo's bicycle",)] = list(generated)
        for path in generated:
            try:
                candidate = (await review["judge"](candidate_judge, Path(path))).output
            except (TimeoutError, ModelHTTPError, UnexpectedModelBehavior) as exc:
                print("Generated keyframe review failed:", path, exc)
                continue
            card.reviews[path] = candidate
            print("Generated bicycle keyframe:", path, candidate.model_dump())
            if candidate.verdict == "PASS":
                source = path
                motion = "The balloons sway gently in the breeze as the camera moves toward the bicycle."
                break
    clip = review["generate_video"](SimpleNamespace(deps=card), motion, source)
    profile = VIDEO_PROFILES[VIDEO_PROFILE]
    width, height = map(int, profile["size"].split("x"))
    frames = iio.imread(clip, plugin="FFMPEG")
    assert frames.shape[:3] == (profile["num_frames"], height, width), frames.shape
    verify_idle(VIDEO_URL)
    print("Decoded approved-keyframe video:", clip, frames.shape, "from", source)
    resumed = await review["judge"](judge, fixtures / approved)
    print("Ollama resumed after WAN:", resumed.output.verdict)


async def check_replay(review, live_card):
    replay = review["Card"](max_batches=1)
    agent = review["media_agent"]
    result = await agent.run(review["brief"], deps=replay, event_stream_handler=review["NamedCallback"](agent))
    print("One-batch replay:", result.output, "reviews:", len(replay.reviews), "clips:", replay.clips)

    if live_card:
        card = review["Card"](replay=False)
        result = await agent.run(review["brief"], deps=card, event_stream_handler=review["NamedCallback"](agent))
        print("Live card:", result.output, "reviews:", card.reviews, "clips:", card.clips)
        assert card.reviews, "The agent did not review any of its own generated keyframes"
        if card.clips:
            assert Path(card.clips[0]).is_file()


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--full", action="store_true", help="also run Q1 and all Q4/Q5 fixture calls")
    parser.add_argument("--offline", action="store_true", help="require a process policy that denies external TCP")
    parser.add_argument("--live-card", action="store_true", help="also let the review agent generate its own batches")
    asyncio.run(main(parser.parse_args()))
