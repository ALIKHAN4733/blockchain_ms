"""DRap: Doctor-Routing & Search-Space Reduction.

Given the patient's symptom vector, DRap narrows the model's candidate
condition space from the full 517-dim vocabulary down to a small
shortlist using TF-IDF-style cosine similarity against condition
templates. Reducing the search space keeps the downstream predictor
focused and makes governance review tractable.
"""

from __future__ import annotations

import json
from dataclasses import dataclass
from pathlib import Path

import numpy as np


@dataclass
class DRapResult:
    candidate_conditions: list[str]
    scores: list[float]
    reduced_vector: np.ndarray


class DRap:
    def __init__(self, templates_path: Path, top_k: int = 10):
        data = json.loads(Path(templates_path).read_text())
        self.conditions: list[str] = data["conditions"]
        self.matrix = np.array(data["matrix"], dtype=np.float32)  # (C, 517)
        self.top_k = top_k
        norms = np.linalg.norm(self.matrix, axis=1, keepdims=True) + 1e-9
        self.matrix_n = self.matrix / norms

    def reduce(self, symptom_vec: np.ndarray) -> DRapResult:
        v = symptom_vec.astype(np.float32)
        nv = v / (np.linalg.norm(v) + 1e-9)
        sims = self.matrix_n @ nv
        idx = np.argsort(-sims)[: self.top_k]
        mask = np.zeros_like(v)
        for i in idx:
            mask = np.maximum(mask, self.matrix[i] > 0)
        reduced = v * mask
        return DRapResult(
            candidate_conditions=[self.conditions[i] for i in idx],
            scores=[float(sims[i]) for i in idx],
            reduced_vector=reduced,
        )
