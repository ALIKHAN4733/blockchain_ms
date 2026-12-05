"""AI Governance guardrails for the prediction layer.

Checks every recommendation before it is returned to the clinician:
  * confidence floor
  * output must be a known Pakistani-formulary medicine
  * no drug-allergy conflict for the patient
  * no contraindicated drug interaction
  * refusal on empty / nonsensical symptom input
Returns (ok, reason).
"""

from __future__ import annotations

import json
from dataclasses import dataclass
from pathlib import Path

import numpy as np


@dataclass
class GovernanceDecision:
    ok: bool
    reason: str


class Guardrails:
    def __init__(self, formulary_path: Path, min_confidence: float = 0.55):
        data = json.loads(Path(formulary_path).read_text())
        self.allowed: set[str] = set(data["medicines"])  # Pakistani formulary
        self.interactions: dict[str, list[str]] = data.get("interactions", {})
        self.min_confidence = min_confidence

    def check(
        self,
        symptom_vec: np.ndarray,
        recommendation: str,
        confidence: float,
        patient_allergies: list[str] | None = None,
        current_meds: list[str] | None = None,
    ) -> GovernanceDecision:
        if symptom_vec.sum() == 0:
            return GovernanceDecision(False, "no symptoms extracted")
        if confidence < self.min_confidence:
            return GovernanceDecision(False, f"low confidence {confidence:.2f}")
        if recommendation not in self.allowed:
            return GovernanceDecision(False, f"{recommendation} not in PK formulary")
        if patient_allergies and recommendation in set(patient_allergies):
            return GovernanceDecision(False, "patient allergic to recommendation")
        bad = set(self.interactions.get(recommendation, []))
        if current_meds and bad.intersection(current_meds):
            return GovernanceDecision(False, "drug-drug interaction")
        return GovernanceDecision(True, "ok")
