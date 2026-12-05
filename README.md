# Symptom-to-Medicine Blockchain Pipeline

Clinical-decision pipeline that turns a patient's free-text symptoms
into a governance-guarded Pakistani-medicine recommendation, with
every submission persisted on-chain via a Solidity smart contract.

## Flow

```
Patient text
  -> BioBERT NER symptom extraction   (src/extractor.py)
  -> DRap search-space reduction      (src/drap.py)
  -> SymptomRepo smart contract       (contracts/SymptomRepo.sol)
  -> Prediction model                 (src/model.py)
  -> AI-governance guardrails         (src/governance.py)
  -> Prediction posted back on-chain
```

Orchestrated by `src/pipeline.py`.

## Data

- MIMIC-III v2.2 Demo (NOTEEVENTS) as source of clinical text
- 517-term symptom vocabulary (`data/symptom_vocab.json`)
- DRap condition templates (`data/drap_templates.json`)
- Pakistani formulary + rules (`data/pk_formulary.json`)

## Quick start

```bash
pip install -r requirements.txt
python scripts/build_vocab.py
python scripts/build_drap_templates.py
python -m src.pipeline "Patient reports fever, cough, and body aches."
```

For the on-chain path set `RPC_URL`, `CONTRACT_ADDRESS`, `ACCOUNT`,
`PRIVATE_KEY` and construct `Pipeline(use_chain=True)`.

## Smart contract

`contracts/SymptomRepo.sol` stores only a sha256 hash of the symptom
vector plus an off-chain content pointer (CID), so no PHI is on-chain.
The predictor service acts as an oracle and writes the recommendation
and governance pass/fail back to the record.

## Layout

```
contracts/   Solidity sources
hardhat/     Hardhat project (deploy scripts + contract tests)
src/         Python pipeline (extractor, drap, model, governance, chain)
api/         FastAPI service
tests/       Pytest unit tests
data/        Vocab, templates, formulary, model, contract ABI
scripts/     One-shot builders + model training
docker/      API Dockerfile (docker-compose.yml at root)
```

## Deploying the contract

```bash
cd hardhat && npm install
npx hardhat test                        # contract unit tests
npx hardhat node                        # local chain in another terminal
npm run deploy:local                    # deploy to localhost
# or
SEPOLIA_RPC=... PRIVATE_KEY=... npm run deploy:sepolia
```

## Running the API

```bash
uvicorn api.service:app --reload
# or
docker compose up --build
curl -X POST localhost:8000/predict \
  -H 'Content-Type: application/json' \
  -d '{"text":"fever cough body aches"}'
```

## Tests

```bash
pytest -q                  # python side
cd hardhat && npx hardhat test   # solidity side
```
