# Blockchain-Governed Agent Referral — Design

**Use-case.** A smart-city healthcare platform runs three AI agents from
different providers: **Triage**, **Specialist**, **Scheduling**. The
Specialist currently forwards its full assessment — including diagnosis
and medications — to the Scheduling agent, which is only allowed to see
booking fields. We design a blockchain-based governance mechanism that
prevents the leak while still letting the referral complete.

---

## 1 · Architecture

```
                 ┌──────────────────────────────────────────────────┐
                 │  GLOBAL GOVERNANCE CHAIN   (Municipal / Hospital)│
                 │  ┌────────────┐ ┌──────────┐ ┌──────────────┐    │
                 │  │ AgentRegistry│ │PolicyRule│ │RevocationList│   │
                 │  │ (DID → pk,  │ │  (ABAC) │ │   (CRL)      │    │
                 │  │   role)     │ │          │ │              │    │
                 │  └────────────┘ └──────────┘ └──────────────┘    │
                 │                   ▲                              │
                 │                   │ 4. fetch policy              │
                 │  ┌─────────────────────────────────────────────┐ │
                 │  │  AuditLog  (append-only, hash+decision only)│ │
                 │  └─────────────────────────────────────────────┘ │
                 └───────────────▲──────────────────────────────────┘
                                 │ 6. anchor audit record
                                 │
     1. request       2. signed msg              7. filtered msg
  ┌─────────┐  ──▶  ┌─────────────┐  ──▶  ┌─────────────────────┐  ──▶  ┌─────────────┐
  │ Triage  │        │  Specialist │        │ Policy Enforcement  │        │ Scheduling  │
  │  Agent  │        │    Agent    │        │     Gateway (PEG)   │        │    Agent    │
  └─────────┘        └─────────────┘        └─────────────────────┘        └─────────────┘
       │                   │                       │   ▲
       │                   │                       │   │ 5. CRL check
       │                   │                       ▼   │
       │          3. encrypt PHI → off-chain
       │          ┌────────────────────┐
       └────────▶ │  Off-chain Record  │  ◀── CID + ciphertext hash anchored on-chain
                  │   Store (IPFS +    │
                  │   per-agent keywrap│
                  └────────────────────┘
```

**Why a split chain**
- **Global chain** holds policies, identities and the hospital-wide audit
  log. Written by the municipal admin. Readable by every participant.
- **Policy Enforcement Gateway (PEG)** is a message proxy every
  inter-agent message traverses. It has no PHI access of its own — it
  only sees the cleartext envelope *that the sender produced* and decides
  what parts to forward. The PEG's code is published and its hash is
  pinned on-chain, so an auditor can prove which binary ran.
- **Off-chain record store** holds actual clinical records as ciphertext
  blobs addressed by CID; only hashes and access pointers ever hit chain.

---

## 2 · Modules and algorithms

### 2.1 AgentRegistry (smart contract)
Maps every agent's **DID** to its public key, provider id and declared
role (TRIAGE | SPECIALIST | SCHEDULING).

```solidity
struct Agent { bytes pk; string role; address provider; uint256 since; }
mapping(bytes32 => Agent) public agents;      // did → Agent
function register(bytes32 did, bytes pk, string role) external onlyProvider;
```

### 2.2 PolicyRule (smart contract, ABAC)
Rule key = `keccak256(senderRole, recipientRole, taskType)`.
Each key maps to an **allowed-fields set** and a **data-class** label.

```solidity
struct Policy { bytes32[] allowedFields; uint8 maxDataClass; bool active; }
mapping(bytes32 => Policy) public policies;
```

Example rows seeded by the municipal admin:

| sender → recipient → task  | allowed fields                         | max class |
|----------------------------|----------------------------------------|-----------|
| TRIAGE → SPECIALIST / review | `symptoms, history_cid`                | CLINICAL  |
| SPECIALIST → SCHEDULING / book | `referral_id, specialty, timeslot`   | BOOKING   |
| SCHEDULING → PATIENT / notify | `appointment_time, location, qr`     | PUBLIC    |

`SPECIALIST → SCHEDULING / book` deliberately **excludes** `diagnosis`
and `medications`.

### 2.3 RevocationList (CRL)
Append-only set of revoked DIDs with reason codes.

```solidity
mapping(bytes32 => uint64) public revokedAt;   // did → timestamp (0 = valid)
function revoke(bytes32 did, uint8 reason) external onlyProvider;
```

The PEG queries `revokedAt(did)` on every message; a non-zero value
blocks delivery and emits `Revoked(did)`. In-flight sessions are closed;
any already-wrapped keys for that agent are rotated by re-encrypting the
affected CIDs for the replacement agent.

### 2.4 Policy Enforcement Gateway (PEG) — off-chain, verifiable
A deterministic Rust/Go service whose source hash is pinned on-chain.

**Algorithm 1 — `enforce(message)`**

```
input : msg = { sender_did, recipient_did, task, fields{k:v}, sig }
output: delivered_msg or REJECT

(1) verify Ed25519 sig over (sender_did, recipient_did, task, fields)
(2) a_s = AgentRegistry.lookup(sender_did)
    a_r = AgentRegistry.lookup(recipient_did)
    if either missing          → REJECT("unknown agent")
(3) if RevocationList.revokedAt(sender_did)   > 0 → REJECT("sender revoked")
    if RevocationList.revokedAt(recipient_did) > 0 → REJECT("recipient revoked")
(4) key = keccak(a_s.role, a_r.role, task)
    p   = PolicyRule.policies(key)
    if !p.active                              → REJECT("no policy")
(5) allowed = set(p.allowedFields)
    extra   = msg.fields.keys() \ allowed
    (6a) if mode == STRICT and extra != ∅     → REJECT("fields disallowed", extra)
    (6b) if mode == REDACT:
            filtered = { k:v for k,v in msg.fields.items() if k in allowed }
            decision = REDACT
         else:
            filtered = msg.fields
            decision = ALLOW
(7) ctxt = encrypt(filtered, pk = a_r.pk)      // E2E to recipient
(8) AuditLog.anchor(
        sender_did, recipient_did, task,
        msg_hash = keccak(msg.fields canonicalized),
        delivered_hash = keccak(filtered canonicalized),
        decision,
        dropped = extra,
        timestamp = now,
        peg_binary_hash = PEG_HASH
    )
(9) return ctxt to recipient
```

The configured default is **REDACT** for provider-to-provider messages
(so the referral still completes), and **STRICT REJECT** for anything
tagged `max_class = PUBLIC` (catches outbound-to-patient leaks).

### 2.5 AuditLog
Append-only, immutable. Stores **only** metadata, never field values.

```solidity
event Decision(
  bytes32 indexed sender, bytes32 indexed recipient, string task,
  bytes32 msgHash, bytes32 deliveredHash,
  uint8 decision,                // 0=ALLOW 1=REDACT 2=REJECT 3=REVOKED
  bytes32 droppedFieldsHash,     // keccak(sorted dropped keys) — no values
  bytes32 pegBinaryHash,
  uint64  ts
);
```

Any auditor can replay: given an off-chain archival envelope + its hash,
reconstruct the decision deterministically and compare against chain.

### 2.6 Off-chain record store
Clinical blobs (notes, diagnosis, medications, imaging) are **always**
written to the encrypted store first by Triage. They are addressed by
`cid`. Each cid has an **Access Policy Pointer (APP)** on chain:

```solidity
struct APP { bytes32 ownerDid; bytes32 policyKey; bytes32 cid; }
```

To read a blob, an agent sends `read(cid)` to the store; the store
checks the APP on chain, checks the caller's role under that policy,
and returns the blob wrapped to the caller's pubkey. The Specialist has
read access to the full record; the Scheduling agent does not — so even
a compromised Specialist cannot smuggle PHI as a `cid`, because
Scheduling cannot resolve a cid outside its APP.

---

## 3 · Confidentiality

| data                                | where                             | protection                                   |
|-------------------------------------|-----------------------------------|----------------------------------------------|
| Clinical notes, diagnosis, meds     | Off-chain record store            | AES-GCM blob + per-recipient key wrap        |
| Message contents between agents     | In-flight to PEG and PEG→recipient| mTLS to PEG; E2E Ed25519 → X25519 to recipient|
| Registry, policies, revocations     | Global chain                      | Public (they are policy, not PHI)            |
| Audit entries                       | Global chain                      | Only hashes, decisions, dropped-field *keys* |
| Field *values* that were dropped    | Nowhere (discarded by PEG)        | Not retained                                 |

**No PHI is ever anchored.** The chain is a policy + audit substrate.
Even the "message hash" is over canonicalised fields, so a dictionary
attack on a known-schema field cannot recover values unless the attacker
already knows them.

---

## 4 · Workflow — two traces

### 4.1 Clean referral (Specialist obeys policy)

```
Specialist                 PEG                           Scheduling     Chain
    │  signed msg           │                                 │           │
    │  {referral_id, R42,   │                                 │           │
    │   specialty, Cardio,  │                                 │           │
    │   timeslot, 2025-12-09│                                 │           │
    │                14:30} │                                 │           │
    ├──────────────────────▶│                                 │           │
    │                       │ verify sig, lookup registry,    │           │
    │                       │ CRL check ✓                     │           │
    │                       │ policy(SPEC,SCHED,book)         │           │
    │                       │   allowed = {referral_id,       │           │
    │                       │              specialty, timeslot}           │
    │                       │ extra = ∅  → ALLOW              │           │
    │                       ├──── encrypt(→pk_sched) ────────▶│           │
    │                       │                                 │ books     │
    │                       ├──────── anchor Decision(ALLOW, dropped=∅) ─▶│
    │                       │                                 │           │
```

**Scheduling receives:** `{ referral_id: R42, specialty: Cardio, timeslot: 2025-12-09T14:30 }`.
**Chain records:** `{ sender: did:spec:7, recipient: did:sched:3, task: "book",
msgHash: 0x8a…, deliveredHash: 0x8a…, decision: ALLOW, dropped: 0x0, ts: ... }`.

### 4.2 Leak attempt (Specialist includes diagnosis + meds)

```
Specialist                 PEG                                        Scheduling     Chain
    │  signed msg           │                                              │           │
    │  {referral_id, R43,   │                                              │           │
    │   specialty, Cardio,  │                                              │           │
    │   timeslot, …,        │                                              │           │
    │   diagnosis, "AF",    │                                              │           │
    │   medications, [...]} │                                              │           │
    ├──────────────────────▶│                                              │           │
    │                       │ sig ✓, registry ✓, CRL ✓                     │           │
    │                       │ policy(SPEC,SCHED,book)                      │           │
    │                       │   allowed = {referral_id, specialty, timeslot}│          │
    │                       │   extra  = {diagnosis, medications}          │           │
    │                       │ mode = REDACT:                               │           │
    │                       │   filtered = {referral_id, specialty, timeslot}          │
    │                       ├──── encrypt(filtered → pk_sched) ───────────▶│           │
    │                       │                                              │ books     │
    │                       ├──── anchor Decision(REDACT,                  │           │
    │                       │                dropped = keccak("diagnosis|medications"))▶│
    │                       │                                              │           │
    │ ◀── notify sender: "fields dropped: [diagnosis, medications]" ────── │           │
```

**Scheduling receives:** exactly the same booking triple as case 4.1 —
no diagnosis, no medications, no way to recover them.
**Chain records:** `{ decision: REDACT, droppedFieldsHash: keccak("diagnosis|medications"),
msgHash ≠ deliveredHash }`. An auditor sees the divergence between
the two hashes and the explicit `REDACT` label, so the leak attempt is
visible in the audit trail — **yet the patient still gets a booking.**

If the system were configured **STRICT** for this policy row, step 6 would
reject the whole message, log `REJECT`, and the Specialist's provider
would be alerted; the Specialist would have to resubmit a compliant
message before any booking happens.

---

## 5 · Answers to the four design questions

**1. Authorization.** Every agent is registered with a DID and public key
in `AgentRegistry`. Every message carries an Ed25519 signature over its
canonical form; the PEG verifies that signature, confirms both sender
and recipient DIDs exist, and confirms neither is in `RevocationList`.
Policy is enforced by role, not by identity — so provider rotation does
not require policy edits. A revoked DID fails step (3) of Algorithm 1,
producing `Decision(REVOKED)`; any wrapped-key material held for that
DID is rotated by the record store so historical ciphertexts become
unreadable to the replaced agent.

**2. Access control.** `PolicyRule` is a classic ABAC table keyed by
`(senderRole, recipientRole, taskType)`. For the leak case,
`SPECIALIST→SCHEDULING / book` allows only
`{referral_id, specialty, timeslot}`. The PEG's step (5) computes
`msg.fields \ allowed` — any non-empty difference triggers REDACT (drop
the extras) or REJECT (block the whole message) depending on the
policy's `maxDataClass`. Section 4.2 shows a mixed payload being
delivered safely: the booking fields go through; the clinical fields
are dropped and the drop is logged.

**3. Confidentiality.** PHI never leaves the off-chain record store
except as ciphertext wrapped to a specific recipient's public key
(X25519 ECDH key wrap over AES-GCM). In-flight traffic is mTLS to the
PEG and E2E from PEG to the recipient. On chain we record only:
registry entries, policy rules, revocations, and **audit metadata**
(`msgHash`, `deliveredHash`, decision, dropped-field *keys only*,
timestamps, PEG binary hash). Field *values* never hit chain; the
record-store CIDs on chain point at ciphertext, so a chain dump by
itself reveals no clinical data.

**4. Workflow.** Section 4 traces both. In the clean case Scheduling
sees the three booking fields and chain logs `ALLOW` with
`msgHash == deliveredHash`. In the leak case Scheduling still sees
exactly those three fields; chain logs `REDACT` with
`msgHash ≠ deliveredHash` and a hash of the dropped field names, so
the compliance team can detect and investigate the attempt without
ever learning the patient's diagnosis.

---

## 6 · Why this design holds up

- **Mediation is unavoidable.** Direct agent-to-agent routes do not
  exist; the PEG is the only path, enforced by network policy and by
  each agent refusing to accept a message not signed by the PEG.
- **Audit is tamper-evident.** `AuditLog` is append-only on chain, so
  neither the Specialist's provider nor the PEG operator can hide an
  attempted leak after the fact.
- **Governance is portable.** Policy edits are chain transactions, not
  code deployments — the municipal admin can tighten the Specialist→
  Scheduling rule to STRICT at any time without a PEG release.
- **No single point of PHI compromise.** Even a fully compromised
  Scheduling agent cannot escalate: its key cannot decrypt records in
  the off-chain store because the store's APP grants it no access.
