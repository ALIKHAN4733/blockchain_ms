"""Build DRap condition templates: a (C, 517) sparse matrix mapping
canonical conditions to their characteristic symptom bits.

Writes data/drap_templates.json."""

from __future__ import annotations

import json
from pathlib import Path


TEMPLATES = {
    "influenza":          ["fever", "cough", "body aches", "fatigue", "chills"],
    "common_cold":        ["cough", "sore throat", "headache"],
    "covid19":            ["fever", "cough", "shortness of breath", "fatigue"],
    "pneumonia":          ["fever", "cough", "chest pain", "shortness of breath"],
    "gastroenteritis":    ["nausea", "vomiting", "diarrhea", "abdominal pain"],
    "migraine":           ["headache", "nausea", "dizziness"],
    "asthma_flare":       ["shortness of breath", "cough", "chest pain"],
    "food_poisoning":     ["nausea", "vomiting", "diarrhea", "abdominal pain", "fever"],
    "pharyngitis":        ["sore throat", "fever", "headache"],
    "allergic_reaction":  ["rash", "shortness of breath", "dizziness"],
}


def main():
    root = Path(__file__).parent.parent / "data"
    vocab = json.loads((root / "symptom_vocab.json").read_text())
    index = {t: i for i, t in enumerate(vocab)}

    conditions, matrix = [], []
    for cond, syms in TEMPLATES.items():
        row = [0] * len(vocab)
        for s in syms:
            if s in index:
                row[index[s]] = 1
        conditions.append(cond)
        matrix.append(row)

    (root / "drap_templates.json").write_text(
        json.dumps({"conditions": conditions, "matrix": matrix})
    )
    print(f"wrote {len(conditions)} condition templates")


if __name__ == "__main__":
    main()
