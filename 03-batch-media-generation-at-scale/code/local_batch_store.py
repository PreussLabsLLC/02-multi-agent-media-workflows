"""Immutable order inputs and crash-safe, per-illustration checkpoints."""

import csv
import hashlib
import io
import json
import os
import re
import sys
import tempfile
from pathlib import Path

from PIL import Image

CODE = Path(__file__).resolve().parent
ROOT = CODE.parents[1]
M1 = ROOT / "01-consistent-media-generation-on-serverless-gpus"
M2 = ROOT / "02-multi-agent-media-workflows" / "code"
sys.path.extend([str(M1 / "code"), str(M2)])


def atomic(path, data):
    path.parent.mkdir(parents=True, exist_ok=True)
    stream = tempfile.NamedTemporaryFile(dir=path.parent, delete=False)
    tmp = Path(stream.name)
    try:
        with stream:
            stream.write(data)
            stream.flush()
            os.fsync(stream.fileno())
        tmp.replace(path)
    finally:
        tmp.unlink(missing_ok=True)


def save(path, value):
    atomic(path, json.dumps(value, sort_keys=True, allow_nan=False).encode())


def read(path):
    return json.loads(path.read_bytes())


def digest(value):
    if not isinstance(value, bytes):
        value = json.dumps(value, sort_keys=True).encode()
    return hashlib.sha256(value).hexdigest()


def safe(value):
    if not re.fullmatch(r"[a-zA-Z0-9][a-zA-Z0-9_-]{0,79}", value):
        raise ValueError(f"Invalid name {value!r}")
    return value


def orders(homework=False):
    from batch_jobs import read_rows

    if not homework:
        return read_rows(M1 / "assets/kids.csv")[:25]
    rows = read_rows(ROOT / "examples/mediafactory/data/kids.csv")
    for row in rows:
        name, age, gift = (row[k] for k in ("name", "age", "wishlist"))
        row.update(
            wish=f"Dear {name}, I hope your Christmas wish for {gift} comes true!",
            greeting=f"Merry Christmas, {name}! Enjoy a little magic at age {age}.",
            prompt=f"Watercolor Christmas storybook still life for age {age}. "
            f"Show these gifts clearly in the foreground: {gift}. "
            "Snowy window, warm fairy lights and pine boughs. No people, faces, "
            "text, letters, logos, brand markings or signatures.",
        )
    return rows


def prepare(folder, rows):
    from batch_inference import load_kids, write_text

    if not rows or len({safe(r["id"]) for r in rows}) != len(rows):
        raise ValueError("Expected nonempty orders with distinct IDs")
    output = io.StringIO()
    writer = csv.DictWriter(output, fieldnames=list(rows[0]))
    writer.writeheader()
    for row in rows:
        if not all(row[k].strip() for k in ("wish", "greeting", "prompt", "wishlist")):
            raise ValueError(f"Incomplete order {row['id']}")
        writer.writerow(row)
    path = folder / "orders.csv"
    atomic(path, output.getvalue().encode())
    for kid in load_kids(len(rows), path):
        save(folder / "cards" / kid.id / "card.json", write_text(kid).model_dump())


def request(row, config):
    # Stable across repartitioning and retries, including a one-record rescue job.
    seed = int(row["seed"]) if "seed" in row else int(digest([config["seed"], row["id"]])[:15], 16)
    return {**config, "id": row["id"], "prompt": row["prompt"].strip(), "seed": seed}


def verify(data, size):
    from batch_jobs import PNG_END

    with Image.open(io.BytesIO(data)) as image:
        if image.format != "PNG" or image.size != (size, size) or not data.endswith(PNG_END):
            raise ValueError("Invalid PNG dimensions or end marker")
        image.verify()
    with Image.open(io.BytesIO(data)) as image:
        image.load()


def publish(folder, req, image, attempt, elapsed):
    buf = io.BytesIO()
    image.save(buf, format="PNG")
    data = buf.getvalue()
    verify(data, req["size"])
    card = folder / "cards" / req["id"]
    # The receipt precedes the atomic image commit. A crash leaves either a
    # matching pair or an invalid checkpoint, never a reusable partial PNG.
    receipt = dict(
        identity=digest(req),
        sha256=digest(data),
        attempt=attempt,
        inference_s=elapsed,
        seed=req["seed"],
    )
    save(card / "generation.json", receipt)
    atomic(card / "illustration.png", data)
    return receipt


def checkpoint(folder, req):
    card = folder / "cards" / req["id"]
    try:
        receipt = read(card / "generation.json")
        data = (card / "illustration.png").read_bytes()
        if receipt["identity"] == digest(req) and receipt["sha256"] == digest(data):
            verify(data, req["size"])
            return receipt
    except (
        FileNotFoundError,
        KeyError,
        TypeError,
        SyntaxError,
        ValueError,
        Image.DecompressionBombError,
    ):
        pass
    except OSError as error:
        if error.errno is not None:
            raise
    return None
