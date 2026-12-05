"""Train a toy predictor on synthetic (symptom-vector -> medicine) pairs.

Replace the synthetic generator with real MIMIC-III v2.2 Demo rows:
  1. Load NOTEEVENTS + DIAGNOSES_ICD + PRESCRIPTIONS
  2. Run SymptomExtractor over each note to get a 517-dim vector
  3. Pair with the first discharge prescription mapped onto the PK formulary
  4. Fit the logistic regression below.

Writes data/model.joblib.
"""

from __future__ import annotations

import json
from pathlib import Path

import joblib
import numpy as np
from sklearn.linear_model import LogisticRegression

ROOT = Path(__file__).parent.parent
DATA = ROOT / "data"


def synth_dataset(n_per_class: int = 60, seed: int = 0):
    rng = np.random.default_rng(seed)
    vocab = json.loads((DATA / "symptom_vocab.json").read_text())
    index = {t: i for i, t in enumerate(vocab)}
    templates = json.loads((DATA / "drap_templates.json").read_text())
    formulary = json.loads((DATA / "pk_formulary.json").read_text())
    rules = formulary["symptom_to_medicine"]
    medicines = formulary["medicines"]

    X, y = [], []
    for cond, row in zip(templates["conditions"], templates["matrix"]):
        base = np.array(row, dtype=np.float32)
        target_med = None
        for sym, med in rules.items():
            if sym in index and base[index[sym]] > 0:
                target_med = med
                break
        if target_med is None:
            target_med = "Paracetamol"
        y_i = medicines.index(target_med)
        for _ in range(n_per_class):
            noisy = base.copy()
            flips = rng.integers(0, len(vocab), size=3)
            noisy[flips] = 1 - noisy[flips]
            X.append(noisy)
            y.append(y_i)
    return np.array(X), np.array(y), medicines


def main():
    X, y, medicines = synth_dataset()
    clf = LogisticRegression(max_iter=500)
    clf.fit(X, y)
    clf.classes_names_ = medicines
    joblib.dump(clf, DATA / "model.joblib")
    print(f"trained on {len(X)} samples, {len(set(y))} classes, saved to {DATA/'model.joblib'}")


if __name__ == "__main__":
    main()
