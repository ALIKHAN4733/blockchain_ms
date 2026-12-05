"""Thin Web3 wrapper around the SymptomRepo smart contract."""

from __future__ import annotations

import hashlib
import json
from dataclasses import dataclass
from pathlib import Path

import numpy as np
from web3 import Web3


ABI = json.loads(
    (Path(__file__).parent.parent / "data" / "SymptomRepo.abi.json").read_text()
)


def hash_vector(v: np.ndarray) -> bytes:
    return hashlib.sha256(v.tobytes()).digest()


@dataclass
class ChainClient:
    rpc_url: str
    contract_address: str
    account: str
    private_key: str

    def __post_init__(self):
        self.w3 = Web3(Web3.HTTPProvider(self.rpc_url))
        self.contract = self.w3.eth.contract(
            address=Web3.to_checksum_address(self.contract_address), abi=ABI
        )

    def _send(self, fn):
        tx = fn.build_transaction({
            "from": self.account,
            "nonce": self.w3.eth.get_transaction_count(self.account),
            "gas": 300_000,
            "gasPrice": self.w3.eth.gas_price,
        })
        signed = self.w3.eth.account.sign_transaction(tx, self.private_key)
        tx_hash = self.w3.eth.send_raw_transaction(signed.rawTransaction)
        return self.w3.eth.wait_for_transaction_receipt(tx_hash)

    def submit_symptoms(self, symptom_vec: np.ndarray, cid: str) -> int:
        h = hash_vector(symptom_vec)
        receipt = self._send(self.contract.functions.submitSymptoms(h, cid))
        ev = self.contract.events.SymptomsSubmitted().process_receipt(receipt)
        return int(ev[0]["args"]["id"])

    def post_prediction(self, record_id: int, prediction: str, governance_ok: bool):
        self._send(
            self.contract.functions.postPrediction(record_id, prediction, governance_ok)
        )
