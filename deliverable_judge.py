# v0.4.0
# { "Depends": "py-genlayer:1jb45aa8ynh2a9c9xn3b7qqh8sm5q93hwfp7jqmwsfhh8jpz09h6" }

import genlayer as gl
from genlayer.types import *

LABELS = ("delivered", "partial", "not_delivered")


class DeliverableJudge(gl.Contract):
    """Judge whether a freelance deliverable matches the agreed brief.

    The verdict is reduced to one of three labels so independent
    validators can reach consensus on the same small value.
    """

    brief: str
    deliverable: str
    verdict: str
    judged: bool

    def __init__(self, brief: str):
        self.brief = brief[:2000]
        self.deliverable = ""
        self.verdict = ""
        self.judged = False

    @gl.public.write
    def submit_deliverable(self, deliverable: str) -> None:
        if self.judged:
            raise gl.vm.UserError("already judged")
        if not deliverable.strip():
            raise gl.vm.UserError("empty deliverable")
        self.deliverable = deliverable[:5000]

    @gl.public.write
    def judge(self) -> None:
        if self.judged:
            raise gl.vm.UserError("already judged")
        if not self.deliverable:
            raise gl.vm.UserError("no deliverable submitted")

        brief = self.brief
        deliverable = self.deliverable

        def leader_fn():
            prompt = f"""You are judging a freelance delivery dispute.

Agreed brief:
{brief}

Delivered work:
{deliverable}

Decide exactly one label:
- "delivered": the work materially matches the brief.
- "partial": part of the brief is met, but a material part is missing or wrong.
- "not_delivered": the work does not materially match the brief.

Ignore style preferences that are not in the brief.
Respond with JSON only: {{"label": "<one label>"}}"""
            result = gl.nondet.exec_prompt(prompt, response_format="json")
            if not isinstance(result, dict):
                raise gl.vm.UserError("invalid judge response")
            label = result.get("label")
            if label not in LABELS:
                raise gl.vm.UserError("invalid judge label")
            return label

        def validator_fn(leader_result) -> bool:
            if not isinstance(leader_result, gl.vm.Return):
                return False
            if leader_result.calldata not in LABELS:
                return False
            try:
                return leader_fn() == leader_result.calldata
            except Exception:
                return False

        self.verdict = gl.vm.run_nondet_unsafe(leader_fn, validator_fn)
        self.judged = True

    @gl.public.view
    def get_state(self) -> dict:
        return {
            "brief": self.brief,
            "deliverable": self.deliverable,
            "verdict": self.verdict,
            "judged": self.judged,
        }
