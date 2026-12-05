"""End-to-end orchestrator implementing the whiteboard flow.

    1. Patient gives symptoms
    2. Extract the symptoms  (BioBERT NER)
       -> Forward request to DRap
       -> DRap reduces the search space
       -> Make the smart-contract record
       -> Store in the repo (on-chain)
       -> Forward the symptoms to the model
    3. Governance-guarded prediction is posted back on-chain.
"""

from __future__ import annotations

import json
import os
from dataclasses import asdict, dataclass
from pathlib import Path

from .extractor import SymptomExtractor
from .drap import DRap
from .model import Predictor
from .governance import Guardrails

DATA = Path(__file__).parent.parent / "data"


@dataclass
class PipelineOutput:
    record_id: int | None
    symptoms: list[str]
    candidates: list[str]
    recommendation: str
    confidence: float
    governance_ok: bool
    reason: str


class Pipeline:
    def __init__(self, use_chain: bool = False):
        self.extractor = SymptomExtractor(DATA / "symptom_vocab.json")
        self.drap = DRap(DATA / "drap_templates.json")
        self.predictor = Predictor(DATA / "model.joblib", DATA / "pk_formulary.json")
        self.guard = Guardrails(DATA / "pk_formulary.json")
        self.chain = None
        if use_chain:
            from .chain import ChainClient
            self.chain = ChainClient(
                rpc_url=os.environ["RPC_URL"],
                contract_address=os.environ["CONTRACT_ADDRESS"],
                account=os.environ["ACCOUNT"],
                private_key=os.environ["PRIVATE_KEY"],
            )

    def run(
        self,
        patient_text: str,
        cid: str = "ipfs://placeholder",
        patient_allergies: list[str] | None = None,
        current_meds: list[str] | None = None,
    ) -> PipelineOutput:
        ex = self.extractor.extract(patient_text)
        reduced = self.drap.reduce(ex.vector)

        record_id = None
        if self.chain is not None:
            record_id = self.chain.submit_symptoms(ex.vector, cid)

        pred = self.predictor.predict(reduced.reduced_vector, ex.symptoms)
        decision = self.guard.check(
            ex.vector, pred.medicine, pred.confidence,
            patient_allergies, current_meds,
        )

        if self.chain is not None and record_id is not None:
            self.chain.post_prediction(
                record_id,
                pred.medicine if decision.ok else "REFUSED",
                decision.ok,
            )

        return PipelineOutput(
            record_id=record_id,
            symptoms=ex.symptoms,
            candidates=reduced.candidate_conditions,
            recommendation=pred.medicine,
            confidence=pred.confidence,
            governance_ok=decision.ok,
            reason=decision.reason,
        )


if __name__ == "__main__":
    import sys
    note = sys.argv[1] if len(sys.argv) > 1 else (
        "Patient presents with high fever, dry cough, and body aches."
    )
    p = Pipeline(use_chain=False)
    out = p.run(note)
    print(json.dumps(asdict(out), indent=2))
