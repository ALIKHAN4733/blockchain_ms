"""BioBERT-based NER symptom extraction.

Loads a BioBERT biomedical NER model from HuggingFace and pulls
symptom/disease mentions out of free-text clinical notes
(e.g. MIMIC-III v2.2 Demo NOTEEVENTS).
Produces a fixed 517-dim multi-hot feature vector over a symptom vocabulary.
"""

from __future__ import annotations

import json
import re
from dataclasses import dataclass
from pathlib import Path

import numpy as np
from transformers import AutoTokenizer, AutoModelForTokenClassification, pipeline

MODEL_ID = "d4data/biomedical-ner-all"
VOCAB_SIZE = 517


@dataclass
class ExtractionResult:
    symptoms: list[str]
    vector: np.ndarray


class SymptomExtractor:
    def __init__(self, vocab_path: Path, device: int = -1):
        self.vocab: list[str] = json.loads(Path(vocab_path).read_text())
        assert len(self.vocab) == VOCAB_SIZE, f"vocab must be {VOCAB_SIZE} terms"
        self.index = {t: i for i, t in enumerate(self.vocab)}

        tok = AutoTokenizer.from_pretrained(MODEL_ID)
        mdl = AutoModelForTokenClassification.from_pretrained(MODEL_ID)
        self.ner = pipeline(
            "ner", model=mdl, tokenizer=tok,
            aggregation_strategy="simple", device=device,
        )

    def _canon(self, term: str) -> str:
        t = term.lower().strip()
        t = re.sub(r"[^a-z0-9\s-]", "", t)
        return re.sub(r"\s+", " ", t)

    def extract(self, text: str) -> ExtractionResult:
        spans = self.ner(text)
        keep = {"Sign_symptom", "Disease_disorder", "Biological_structure",
                "Detailed_description", "History"}
        found: set[str] = set()
        for s in spans:
            if s["entity_group"] not in keep:
                continue
            term = self._canon(s["word"])
            if term in self.index:
                found.add(term)
                continue
            for vocab_term in self.vocab:
                if vocab_term.startswith("symptom_"):
                    continue
                if vocab_term in term or term in vocab_term:
                    found.add(vocab_term)
                    break

        text_canon = self._canon(text)
        for vocab_term in self.vocab:
            if vocab_term.startswith("symptom_"):
                continue
            if vocab_term in text_canon:
                found.add(vocab_term)

        vec = np.zeros(VOCAB_SIZE, dtype=np.float32)
        for t in found:
            vec[self.index[t]] = 1.0
        return ExtractionResult(symptoms=sorted(found), vector=vec)


if __name__ == "__main__":
    import sys
    vocab = Path(__file__).parent.parent / "data" / "symptom_vocab.json"
    ex = SymptomExtractor(vocab)
    note = sys.argv[1] if len(sys.argv) > 1 else "Patient reports fever, cough, and chest pain for 3 days."
    r = ex.extract(note)
    print(json.dumps({"symptoms": r.symptoms, "nnz": int(r.vector.sum())}, indent=2))
