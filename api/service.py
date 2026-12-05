"""FastAPI wrapper around the symptom-to-medicine pipeline."""

from __future__ import annotations

import os
from dataclasses import asdict

from fastapi import FastAPI
from pydantic import BaseModel

from src.pipeline import Pipeline

app = FastAPI(title="Symptom Blockchain API")
pipeline = Pipeline(use_chain=os.environ.get("USE_CHAIN") == "1")


class Request(BaseModel):
    text: str
    cid: str = "ipfs://placeholder"
    allergies: list[str] = []
    current_meds: list[str] = []


@app.get("/health")
def health():
    return {"ok": True}


@app.post("/predict")
def predict(req: Request):
    out = pipeline.run(req.text, req.cid, req.allergies, req.current_meds)
    return asdict(out)
