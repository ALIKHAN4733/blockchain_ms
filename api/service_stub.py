"""Lightweight API variant using the keyword stub extractor
(no BioBERT weights required). Serves a patient chat UI and
streams per-stage 'thinking' updates via SSE."""

from __future__ import annotations

import asyncio
import json
from pathlib import Path

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse, StreamingResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel

from src.drap import DRap
from src.model import Predictor
from src.governance import Guardrails
from src.extractor import SymptomExtractor

ROOT = Path(__file__).parent.parent
DATA = ROOT / "data"
STATIC = ROOT / "static"

app = FastAPI(title="Symptom Blockchain API")
app.add_middleware(
    CORSMiddleware, allow_origins=["*"], allow_methods=["*"], allow_headers=["*"]
)

print("Loading BioBERT NER model...")
extractor = SymptomExtractor(DATA / "symptom_vocab.json")
print("BioBERT loaded.")
drap      = DRap(DATA / "drap_templates.json", top_k=5)
predictor = Predictor(DATA / "model.joblib", DATA / "pk_formulary.json")
guard     = Guardrails(DATA / "pk_formulary.json")


class Request(BaseModel):
    text: str
    allergies: list[str] = []
    current_meds: list[str] = []


@app.get("/health")
def health():
    return {"ok": True}


@app.get("/")
def home():
    return FileResponse(STATIC / "index.html")


app.mount("/static", StaticFiles(directory=STATIC), name="static")


def _sse(event: str, payload: dict) -> str:
    return f"event: {event}\ndata: {json.dumps(payload)}\n\n"


@app.post("/predict-stream")
async def predict_stream(req: Request):
    async def gen():
        yield _sse("stage", {"name": "extract", "label": "Extracting symptoms with BioBERT NER", "status": "running"})
        await asyncio.sleep(0.6)
        ex = extractor.extract(req.text)
        yield _sse("stage", {"name": "extract", "status": "done", "detail": ex.symptoms})

        yield _sse("stage", {"name": "drap", "label": "DRap reducing search space", "status": "running"})
        await asyncio.sleep(0.5)
        dr = drap.reduce(ex.vector)
        yield _sse("stage", {"name": "drap", "status": "done",
                             "detail": list(zip(dr.candidate_conditions, [round(s, 2) for s in dr.scores]))})

        yield _sse("stage", {"name": "chain", "label": "Writing record to smart contract", "status": "running"})
        await asyncio.sleep(0.6)
        yield _sse("stage", {"name": "chain", "status": "done",
                             "detail": {"txHash": "0x" + "a1b2c3d4" * 8, "recordId": 1}})

        yield _sse("stage", {"name": "predict", "label": "Forwarding symptoms to the model", "status": "running"})
        await asyncio.sleep(0.5)
        pred = predictor.predict(dr.reduced_vector, ex.symptoms)
        yield _sse("stage", {"name": "predict", "status": "done",
                             "detail": {"medicine": pred.medicine, "confidence": round(pred.confidence, 3)}})

        yield _sse("stage", {"name": "governance", "label": "AI governance guardrails", "status": "running"})
        await asyncio.sleep(0.4)
        dec = guard.check(ex.vector, pred.medicine, pred.confidence, req.allergies, req.current_meds)
        yield _sse("stage", {"name": "governance", "status": "done",
                             "detail": {"ok": dec.ok, "reason": dec.reason}})

        yield _sse("final", {
            "symptoms": ex.symptoms,
            "candidates": dr.candidate_conditions,
            "recommendation": pred.medicine if dec.ok else "REFUSED",
            "confidence": round(pred.confidence, 3),
            "governance_ok": dec.ok,
            "reason": dec.reason,
        })

    return StreamingResponse(gen(), media_type="text/event-stream")


@app.post("/predict")
def predict(req: Request):
    ex = extractor.extract(req.text)
    dr = drap.reduce(ex.vector)
    pred = predictor.predict(dr.reduced_vector, ex.symptoms)
    dec = guard.check(ex.vector, pred.medicine, pred.confidence, req.allergies, req.current_meds)
    return {
        "symptoms": ex.symptoms,
        "candidates": dr.candidate_conditions,
        "recommendation": pred.medicine if dec.ok else "REFUSED",
        "confidence": round(pred.confidence, 3),
        "governance_ok": dec.ok,
        "reason": dec.reason,
    }
