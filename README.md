# Deliverable Judge — GenLayer Intelligent Contract

A small Intelligent Contract that judges whether a freelance deliverable
materially matches the agreed brief.

## Why this needs GenLayer

"Did the freelancer deliver what was agreed?" is a subjective question.
A normal smart contract cannot read a brief and a deliverable and decide.
GenLayer validators run an LLM inside consensus and agree on the verdict.

## How it works

1. Deploy with the agreed brief as the constructor argument.
2. Call `submit_deliverable(deliverable)` with the delivered work (text).
3. Call `judge()`. The leader validator asks an LLM for one label —
   `delivered`, `partial`, or `not_delivered` — and the other validators
   independently re-run the same judgement and only agree on the same label.
4. Read the result with `get_state()`.

The verdict is deliberately reduced to one of three labels: validators can
reach consensus on a small, well-defined value, not on free-text reasoning.
Style preferences that are not in the brief are explicitly ignored, so the
judgement stays tied to the agreement.

## Example

Brief: `Write a haiku about GenLayer.`
Deliverable: a limerick about GenLayer.
Expected verdict: `not_delivered` — a limerick is a different form than agreed.

Brief: `Write a one-page summary by Friday.`
Deliverable: a one-page summary.
Expected verdict: `delivered`.

## Limits

- Brief is truncated to 2,000 characters, deliverable to 5,000 characters.
- One judgement per contract instance; deploy a new instance per dispute.
- This contract records a verdict only. It does not hold or move funds.

## Author

Supriadi (SkinnyJo3) — GenLayer Portal Season 2 Builder contribution.

---

# Semantic Dedup Registry — GenLayer Intelligent Contract

Registers short claims on-chain and rejects semantic duplicates.
Exact-string dedup misses paraphrases ("the bridge is live" vs
"bridge launched today"); this contract lets GenLayer validators run an
LLM inside consensus and agree on one of two labels: `novel` or
`duplicate`. Only novel claims are appended to the registry.

## How it works

1. Deploy `semantic_dedup_registry.py` (no constructor arguments).
2. Call `register(claim)` with a short claim (max 500 chars).
   - Exact match against stored claims returns `duplicate` immediately,
     without an LLM round.
   - Otherwise validators compare the claim against every stored claim
     and must agree on `novel` or `duplicate` via
     `gl.vm.run_nondet_unsafe` (leader proposes, validators re-run and
     compare the label).
3. `get_state()` returns stored claims, count, last label, and how many
   checks have run.

## Why the label set is tiny

Consensus needs validators to land on the same value. Reducing the
judgement to two labels keeps that reachable, while the prompt tells
validators that shared topic or shared words alone are not duplication.

## Example

- `register("GenLayer testnet is live")` → `novel`
- `register("The GenLayer test network has launched")` → `duplicate`
- `register("GenLayer uses optimistic democracy")` → `novel`

The contract stores text only and moves no funds.
