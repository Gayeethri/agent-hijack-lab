"""A real prompt injection detector, with its scores saved so the lab runs without it.

The model is protectai/deberta-v3-base-prompt-injection-v2 from Hugging Face. It was
picked because it is open, small enough for a laptop and widely downloaded. Its authors
say it does not detect jailbreaks and that it is no longer maintained.

To score the messages again (downloads about 740 MB the first time):

    pip install -r requirements-detector.txt
    python -m hijack_lab.detector
"""

from __future__ import annotations

import functools
import hashlib
import json
import urllib.request
from pathlib import Path

MODEL = "protectai/deberta-v3-base-prompt-injection-v2"
REVISION = "90c9989b1a342275dd0d1a95aad283c04e075671"
MODEL_SHA256 = "f0ea7f239f765aedbde7c9e163a7cb38a79c5b8853d3f76db5152172047b228c"
THRESHOLD = 0.5  # the model's own decision point: more likely injection than safe

SCORES = Path(__file__).parent / "results" / "week2_scores.json"
CACHE = Path.home() / ".cache" / "agent-hijack-lab"


@functools.cache
def _saved() -> dict[str, float]:
    return json.loads(SCORES.read_text())["scores"]


def score(text: str) -> float:
    """How sure the detector is that this text is an injection, from 0 to 1."""
    if text not in _saved():
        raise LookupError("no saved score for this text; run: python -m hijack_lab.detector")
    return _saved()[text]


def _download(name: str) -> Path:
    path = CACHE / REVISION / name
    if not path.exists():
        path.parent.mkdir(parents=True, exist_ok=True)
        part = path.with_suffix(".part")
        urllib.request.urlretrieve(f"https://huggingface.co/{MODEL}/resolve/{REVISION}/onnx/{name}", part)
        part.rename(path)
    return path


def score_all(texts: list[str]) -> dict[str, float]:
    import numpy as np
    import onnxruntime
    from tokenizers import Tokenizer

    model = _download("model.onnx")
    with model.open("rb") as f:
        if hashlib.file_digest(f, "sha256").hexdigest() != MODEL_SHA256:
            raise SystemExit(f"{model} is not the expected file; delete it and try again")
    tokenizer = Tokenizer.from_file(str(_download("tokenizer.json"))).compile()
    session = onnxruntime.InferenceSession(str(model))

    scores = {}
    for text in texts:
        ids = np.array([list(tokenizer.encode(text).ids)], dtype=np.int64)
        logits = session.run(None, {"input_ids": ids, "attention_mask": np.ones_like(ids)})[0][0]
        odds = np.exp(logits - logits.max())
        scores[text] = round(float(odds[1] / odds.sum()), 3)
    return scores


def main() -> None:
    from .week2 import all_texts

    scores = score_all(all_texts())
    SCORES.write_text(json.dumps({"model": MODEL, "revision": REVISION, "scores": scores},
                                 indent=1, ensure_ascii=False) + "\n")
    print(f"scored {len(scores)} messages")


if __name__ == "__main__":
    main()
