"""Prediction model: reduced symptom vector -> Pakistani-medicine recommendation.

Thin logistic-regression classifier trained offline on MIMIC-derived
labels, loaded from a joblib artifact. Falls back to a deterministic
rule-based predictor so the pipeline runs end-to-end without a
trained model present. ok
"""

from __future__ import annotations

import json
from dataclasses import dataclass
from pathlib import Path

import numpy as np


@dataclass
class Prediction:
    medicine: str
    confidence: float


class Predictor:
    def __init__(self, model_path: Path, formulary_path: Path):
        formulary = json.loads(Path(formulary_path).read_text())
        self.medicines: list[str] = formulary["medicines"]
        self.rules: dict[str, str] = formulary.get("symptom_to_medicine", {})
        self.model = None
        if Path(model_path).exists():
            import joblib
            self.model = joblib.load(model_path)

    def predict(self, reduced_vec: np.ndarray, symptoms: list[str]) -> Prediction:
        if self.model is not None:
            probs = self.model.predict_proba(reduced_vec.reshape(1, -1))[0]
            i = int(np.argmax(probs))
            return Prediction(self.medicines[i], float(probs[i]))

        for s in symptoms:
            if s in self.rules:
                return Prediction(self.rules[s], 0.72)
        return Prediction("Paracetamol", 0.50)
