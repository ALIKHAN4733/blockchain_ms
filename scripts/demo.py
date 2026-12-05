"""Runs the pipeline end-to-end with a keyword-based extractor stub,
so the demo works without downloading BioBERT weights.
Swap StubExtractor -> SymptomExtractor once transformers is installed."""

from __future__ import annotations

import json
import re
from dataclasses import asdict, dataclass
from pathlib import Path

import numpy as np

from src.drap import DRap
from src.model import Predictor
from src.governance import Guardrails

ROOT = Path(__file__).parent.parent
DATA = ROOT / "data"


@dataclass
class ExRes:
    symptoms: list[str]
    vector: np.ndarray


class StubExtractor:
    def __init__(self, vocab_path: Path):
        self.vocab = json.loads(vocab_path.read_text())
        self.index = {t: i for i, t in enumerate(self.vocab)}

    def extract(self, text: str) -> ExRes:
        text_l = re.sub(r"[^a-z0-9\s]", " ", text.lower())
        found = []
        for term in self.vocab:
            if term.startswith("symptom_"):
                continue
            if term in text_l:
                found.append(term)
        v = np.zeros(len(self.vocab), dtype=np.float32)
        for t in found:
            v[self.index[t]] = 1.0
        return ExRes(symptoms=found, vector=v)


def run(note: str, allergies=None, meds=None):
    ex  = StubExtractor(DATA / "symptom_vocab.json").extract(note)
    drap = DRap(DATA / "drap_templates.json", top_k=5).reduce(ex.vector)
    pred = Predictor(DATA / "model.joblib", DATA / "pk_formulary.json").predict(
        drap.reduced_vector, ex.symptoms
    )
    dec = Guardrails(DATA / "pk_formulary.json").check(
        ex.vector, pred.medicine, pred.confidence, allergies, meds
    )
    return {
        "input": note,
        "symptoms": ex.symptoms,
        "candidates": drap.candidate_conditions,
        "candidate_scores": [round(s, 3) for s in drap.scores],
        "recommendation": pred.medicine,
        "confidence": round(pred.confidence, 3),
        "governance_ok": dec.ok,
        "reason": dec.reason,
    }


if __name__ == "__main__":
    for note in [
        "Patient reports fever, cough, and body aches for 3 days.",
        "Severe headache with nausea and dizziness since morning.",
        "Shortness of breath and chest pain on exertion.",
        "Diarrhea and abdominal pain after eating street food.",
        "",
    ]:
        print("=" * 70)
        print(json.dumps(run(note), indent=2))
