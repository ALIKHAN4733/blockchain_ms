import json
from pathlib import Path

import numpy as np

from src.drap import DRap

DATA = Path(__file__).parent.parent / "data"


def test_drap_reduces_to_topk():
    vocab = json.loads((DATA / "symptom_vocab.json").read_text())
    idx = {t: i for i, t in enumerate(vocab)}
    v = np.zeros(len(vocab), dtype=np.float32)
    for s in ("fever", "cough", "body aches"):
        v[idx[s]] = 1.0

    drap = DRap(DATA / "drap_templates.json", top_k=3)
    r = drap.reduce(v)
    assert len(r.candidate_conditions) == 3
    assert "influenza" in r.candidate_conditions
    assert r.reduced_vector.shape == v.shape
    assert r.reduced_vector.sum() > 0
