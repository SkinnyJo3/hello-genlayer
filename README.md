# hello-genlayer

GenLayer Intelligent Contracts by SkinnyJo3 (GenLayer Portal Season 2, Builder).

## Deliverable Judge V2 — `deliverable_judge_v2.py`

Settles a freelance delivery dispute against an agreed brief. The client
deploys with the brief and the freelancer address; only the freelancer can
submit the deliverable; validators independently re-run an LLM assessment
inside consensus and must agree on the verdict label (`delivered`, `partial`,
`not_delivered`), with a 0-100 completion score compared within a tolerance
and a one-sentence reason stored on-chain. One appeal with additional
evidence is allowed before the verdict is final.

- Runner: `py-genlayer:kzybg95x1gn21dw72m7hyg0maaap04n4nx55j9yt6fkdqxtz6bz0` (GenVM v0.4)
- Deployed (Studio): https://explorer-studio.genlayer.com/address/0x6b411954E5327318C74a1d247285D523dAba7661
- Deploy tx: `0xc37cb978b348b239bf2ed8ad7df6cce71d8b8e0344cfcad682399cb65206bc8d`
- Verified: `genvm-lint check` ok, Studio schema dry-run ok, `get_state()` reads back live.

## Semantic Dedup Registry V2 — `semantic_dedup_registry_v2.py`

Registers short claims on-chain and rejects semantic duplicates. Exact
normalized matches are rejected deterministically; otherwise validators run
an LLM inside consensus and must agree on the label (`novel` / `duplicate`)
and, for duplicates, on which existing claim it duplicates. Only novel
claims are stored, each with category and submitter, with running counters
for checks and rejected duplicates. Comparison is capped at the most recent
50 claims so checks stay bounded.

- Runner: `py-genlayer:kzybg95x1gn21dw72m7hyg0maaap04n4nx55j9yt6fkdqxtz6bz0` (GenVM v0.4)
- Deployed (Studio): https://explorer-studio.genlayer.com/address/0x135C96A96679f393A25ba1f9203049B97F7B8935
- Deploy tx: `0x88daa75a72e96a61ce6952e4de5825976cad3e8f0749d39e610f67270261feed`
- Verified: `genvm-lint check` ok, Studio schema dry-run ok, `get_state()` reads back live.

## V1 contracts

`deliverable_judge.py` and `semantic_dedup_registry.py` are the original
versions. They paired a legacy runner pin with the current API, which the
legacy runner does not support; V2 above fixes the pin, the API surface
(`gl.contract.Contract`, `gl.vm.run_nondet`, `DynArray` storage), and adds
the lifecycle/scoring/appeal and category/counter/match-index substance.
