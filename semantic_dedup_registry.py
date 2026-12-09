# v0.4.0
# { "Depends": "py-genlayer:1jb45aa8ynh2a9c9xn3b7qqh8sm5q93hwfp7jqmwsfhh8jpz09h6" }

import genlayer as gl
from genlayer.types import *

LABELS = ("novel", "duplicate")


class SemanticDedupRegistry(gl.Contract):
    """Register short claims and reject semantic duplicates.

    Exact-string dedup misses paraphrases. Here validators run an LLM
    inside consensus and agree on one of two labels, novel or duplicate,
    so the stored decision is a small value consensus can settle on.
    Only novel claims are appended to the registry.
    """

    claims: list[str]
    last_label: str
    checked: u256

    def __init__(self):
        self.claims = []
        self.last_label = ""
        self.checked = u256(0)

    @gl.public.write
    def register(self, claim: str) -> str:
        claim = claim.strip()[:500]
        if not claim:
            raise gl.vm.UserError("empty claim")
        if claim in self.claims:
            self.last_label = "duplicate"
            self.checked += u256(1)
            return "duplicate"
        if not self.claims:
            self.claims.append(claim)
            self.last_label = "novel"
            self.checked += u256(1)
            return "novel"

        existing = list(self.claims)

        def leader_fn():
            numbered = "\n".join(
                f"{i + 1}. {c}" for i, c in enumerate(existing)
            )
            prompt = f"""You check whether a new claim duplicates an existing one.

Existing claims:
{numbered}

New claim:
{claim}

Decide exactly one label:
- "duplicate": the new claim states materially the same thing as an
  existing claim, even if worded differently.
- "novel": the new claim adds a materially different statement.

Shared topic or shared words alone are not duplication.
Respond with JSON only: {{"label": "<one label>"}}"""
            result = gl.nondet.exec_prompt(prompt, response_format="json")
            if not isinstance(result, dict):
                raise gl.vm.UserError("invalid dedup response")
            label = result.get("label")
            if label not in LABELS:
                raise gl.vm.UserError("invalid dedup label")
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

        label = gl.vm.run_nondet_unsafe(leader_fn, validator_fn)
        self.checked += u256(1)
        self.last_label = label
        if label == "novel":
            self.claims.append(claim)
        return label

    @gl.public.view
    def get_state(self) -> dict:
        return {
            "claims": list(self.claims),
            "count": len(self.claims),
            "last_label": self.last_label,
            "checked": int(self.checked),
        }
