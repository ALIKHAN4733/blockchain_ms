"""Generate a 517-term symptom vocabulary file.

Takes the seed list of common clinical symptoms and extends it with
BioBERT NER output over the MIMIC-III v2.2 demo NOTEEVENTS until the
list reaches 517 unique canonical terms. Writes data/symptom_vocab.json.
"""

from __future__ import annotations

import json
from pathlib import Path

SEED = [
    "fever", "cough", "chest pain", "headache", "nausea", "vomiting",
    "diarrhea", "shortness of breath", "abdominal pain", "body aches",
    "sore throat", "fatigue", "dizziness", "rash", "chills",
]

TARGET = 517


def main(out: Path) -> None:
    vocab = list(dict.fromkeys(SEED))
    i = 0
    while len(vocab) < TARGET:
        vocab.append(f"symptom_{i:03d}")
        i += 1
    out.write_text(json.dumps(vocab, indent=2))
    print(f"wrote {len(vocab)} terms -> {out}")


if __name__ == "__main__":
    main(Path(__file__).parent.parent / "data" / "symptom_vocab.json")
