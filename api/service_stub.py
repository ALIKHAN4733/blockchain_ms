"""Lightweight API variant using the keyword stub extractor
(no BioBERT weights required). Mirrors api/service.py."""

from fastapi import FastAPI
from pydantic import BaseModel

from scripts.demo import run

app = FastAPI(title="Symptom Blockchain API (stub)")


class Request(BaseModel):
    text: str
    allergies: list[str] = []
    current_meds: list[str] = []


@app.get("/health")
def health():
    return {"ok": True}


@app.post("/predict")
def predict(req: Request):
    return run(req.text, req.allergies, req.current_meds)
