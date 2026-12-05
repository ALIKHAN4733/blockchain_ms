from pathlib import Path

import numpy as np

from src.governance import Guardrails

DATA = Path(__file__).parent.parent / "data"


def _vec(n=517, nnz=3):
    v = np.zeros(n, dtype=np.float32)
    v[:nnz] = 1.0
    return v


def test_accepts_known_medicine_above_threshold():
    g = Guardrails(DATA / "pk_formulary.json")
    d = g.check(_vec(), "Panadol", 0.9)
    assert d.ok


def test_rejects_unknown_medicine():
    g = Guardrails(DATA / "pk_formulary.json")
    d = g.check(_vec(), "Oxycontin", 0.9)
    assert not d.ok


def test_rejects_low_confidence():
    g = Guardrails(DATA / "pk_formulary.json")
    d = g.check(_vec(), "Panadol", 0.1)
    assert not d.ok


def test_rejects_on_allergy():
    g = Guardrails(DATA / "pk_formulary.json")
    d = g.check(_vec(), "Panadol", 0.9, patient_allergies=["Panadol"])
    assert not d.ok


def test_rejects_on_interaction():
    g = Guardrails(DATA / "pk_formulary.json")
    d = g.check(_vec(), "Disprin", 0.9, current_meds=["Brufen"])
    assert not d.ok


def test_rejects_empty_symptoms():
    g = Guardrails(DATA / "pk_formulary.json")
    d = g.check(np.zeros(517, dtype=np.float32), "Panadol", 0.9)
    assert not d.ok
