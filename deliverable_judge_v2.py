# v0.4.0
# { "Depends": "py-genlayer:kzybg95x1gn21dw72m7hyg0maaap04n4nx55j9yt6fkdqxtz6bz0" }

import genlayer as gl
from genlayer.types import *

LABELS = ("delivered", "partial", "not_delivered")
ERROR_EXPECTED = "[EXPECTED]"
ERROR_LLM = "[LLM_ERROR]"


class DeliverableJudgeV2(gl.contract.Contract):
    """Settle a freelance delivery dispute against an agreed brief.

    Boundary: the brief and the delivered work are supplied as text by
    the two parties; this contract owns only the consensus judgment.
    Validators independently re-run the same assessment and must agree
    on the verdict label, with the 0-100 completion score compared
    within a tolerance, before any verdict is stored. One appeal with
    additional evidence is allowed, so a first verdict is not final
    when a party can show material the judges had not seen.

    Lifecycle: awaiting_deliverable -> submitted -> judged, with one
    optional appeal round: judged -> appealed -> judged (final).
    """

    client: Address
    freelancer: Address
    brief: str
    deliverable: str
    appeal_evidence: str
    status: str
    verdict: str
    score: u256
    reason: str
    appeals_used: u256

    def __init__(self, brief: str, freelancer: Address):
        if not brief.strip():
            raise gl.vm.UserError(f"{ERROR_EXPECTED} empty brief")
        self.client = gl.message.sender_address
        self.freelancer = freelancer
        self.brief = brief[:3000]
        self.deliverable = ""
        self.appeal_evidence = ""
        self.status = "awaiting_deliverable"
        self.verdict = ""
        self.score = u256(0)
        self.reason = ""
        self.appeals_used = u256(0)

    @gl.public.write
    def submit_deliverable(self, deliverable: str) -> None:
        if gl.message.sender_address != self.freelancer:
            raise gl.vm.UserError(f"{ERROR_EXPECTED} only freelancer submits")
        if self.status != "awaiting_deliverable":
            raise gl.vm.UserError(f"{ERROR_EXPECTED} deliverable already in")
        if not deliverable.strip():
            raise gl.vm.UserError(f"{ERROR_EXPECTED} empty deliverable")
        self.deliverable = deliverable[:6000]
        self.status = "submitted"

    @gl.public.write
    def appeal(self, evidence: str) -> None:
        sender = gl.message.sender_address
        if sender != self.client and sender != self.freelancer:
            raise gl.vm.UserError(f"{ERROR_EXPECTED} only a party can appeal")
        if self.status != "judged":
            raise gl.vm.UserError(f"{ERROR_EXPECTED} nothing to appeal yet")
        if int(self.appeals_used) >= 1:
            raise gl.vm.UserError(f"{ERROR_EXPECTED} appeal already used")
        if not evidence.strip():
            raise gl.vm.UserError(f"{ERROR_EXPECTED} empty appeal evidence")
        self.appeal_evidence = evidence[:3000]
        self.appeals_used = u256(1)
        self.status = "appealed"

    @gl.public.write
    def judge(self) -> None:
        if self.status not in ("submitted", "appealed"):
            raise gl.vm.UserError(f"{ERROR_EXPECTED} not ready to judge")

        brief = self.brief
        deliverable = self.deliverable
        evidence = self.appeal_evidence

        def leader_fn():
            prompt = f"""You are judging a freelance delivery dispute.

Agreed brief:
{brief}

Delivered work:
{deliverable}

Additional appeal evidence (may be empty):
{evidence}

Decide exactly one label:
- "delivered": the work materially matches the brief.
- "partial": part of the brief is met, but a material part is missing or wrong.
- "not_delivered": the work does not materially match the brief.

Ignore style preferences that are not in the brief. Also give a
completion score from 0 to 100 and one short reason sentence.
Respond with JSON only:
{{"label": "<one label>", "score": <0-100>, "reason": "<one sentence>"}}"""
            result = gl.nondet.exec_prompt(prompt, response_format="json")
            if not isinstance(result, dict):
                raise gl.vm.UserError(f"{ERROR_LLM} non-dict judge response")
            label = result.get("label")
            if label not in LABELS:
                raise gl.vm.UserError(f"{ERROR_LLM} invalid judge label")
            try:
                score = int(round(float(str(result.get("score")))))
            except (ValueError, TypeError):
                raise gl.vm.UserError(f"{ERROR_LLM} invalid judge score")
            score = max(0, min(100, score))
            # Keep label and score consistent so consensus compares a
            # coherent pair, not two independent guesses.
            if label == "delivered" and score < 80:
                score = 80
            if label == "not_delivered" and score > 30:
                score = 30
            reason = str(result.get("reason", ""))[:300]
            return {"label": label, "score": score, "reason": reason}

        def validator_fn(leader_result) -> bool:
            if not isinstance(leader_result, gl.vm.Return):
                return False
            leader = leader_result.calldata
            if not isinstance(leader, dict) or leader.get("label") not in LABELS:
                return False
            try:
                mine = leader_fn()
            except Exception:
                return False
            if mine["label"] != leader["label"]:
                return False
            return abs(mine["score"] - int(leader["score"])) <= 20

        outcome = gl.vm.run_nondet(leader_fn, validator_fn)
        self.verdict = outcome["label"]
        self.score = u256(int(outcome["score"]))
        self.reason = outcome["reason"]
        self.status = "judged"

    @gl.public.view
    def get_state(self) -> dict:
        return {
            "client": str(self.client),
            "freelancer": str(self.freelancer),
            "brief": self.brief,
            "deliverable": self.deliverable,
            "status": self.status,
            "verdict": self.verdict,
            "score": int(self.score),
            "reason": self.reason,
            "appeals_used": int(self.appeals_used),
        }
