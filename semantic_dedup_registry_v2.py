# v0.4.0
# { "Depends": "py-genlayer:kzybg95x1gn21dw72m7hyg0maaap04n4nx55j9yt6fkdqxtz6bz0" }

import genlayer as gl
from genlayer.storage import DynArray
from genlayer.types import *

LABELS = ("novel", "duplicate")
ERROR_EXPECTED = "[EXPECTED]"
ERROR_LLM = "[LLM_ERROR]"
MAX_COMPARE = 50


def _normalize(text: str) -> str:
    return " ".join(text.lower().split()).strip(" .!?")


class SemanticDedupRegistryV2(gl.contract.Contract):
    """Register short claims and reject semantic duplicates.

    Exact-string dedup misses paraphrases, so the duplicate decision
    is made by validators running an LLM inside consensus: each
    validator independently re-checks the new claim against the
    registered ones and must agree on the label before anything is
    stored. Only novel claims are appended, each with its category
    and submitter, and running counters expose how many checks ran
    and how many were rejected as duplicates.

    Deterministic fast paths run first: a normalized exact match is a
    duplicate without an LLM call, and the first claim is novel.
    Comparison is capped at the most recent MAX_COMPARE claims so a
    check stays bounded as the registry grows.
    """

    claims: DynArray[str]
    categories: DynArray[str]
    submitters: DynArray[str]
    last_label: str
    last_match: u256
    checked: u256
    duplicates_rejected: u256

    def __init__(self):
        self.last_label = ""
        self.last_match = u256(0)
        self.checked = u256(0)
        self.duplicates_rejected = u256(0)

    @gl.public.write
    def register(self, claim: str, category: str) -> str:
        claim = claim.strip()[:500]
        category = category.strip()[:60] or "general"
        if not claim:
            raise gl.vm.UserError(f"{ERROR_EXPECTED} empty claim")

        normalized = _normalize(claim)
        for i in range(len(self.claims)):
            if _normalize(self.claims[i]) == normalized:
                self.checked += u256(1)
                self.duplicates_rejected += u256(1)
                self.last_label = "duplicate"
                self.last_match = u256(i + 1)
                return "duplicate"

        if len(self.claims) == 0:
            return self._append(claim, category)

        start = max(0, len(self.claims) - MAX_COMPARE)
        existing = [self.claims[i] for i in range(start, len(self.claims))]

        def leader_fn():
            numbered = "\n".join(
                f"{start + i + 1}. {c}" for i, c in enumerate(existing)
            )
            prompt = f"""You check whether a new claim duplicates an existing one.

Existing claims (numbered):
{numbered}

New claim:
{claim}

Decide exactly one label:
- "duplicate": the new claim states materially the same thing as an
  existing claim, even if worded differently.
- "novel": the new claim adds a materially different statement.

Shared topic or shared words alone are not duplication. If duplicate,
give the number of the existing claim it duplicates; if novel, give 0.
Respond with JSON only: {{"label": "<one label>", "match": <number>}}"""
            result = gl.nondet.exec_prompt(prompt, response_format="json")
            if not isinstance(result, dict):
                raise gl.vm.UserError(f"{ERROR_LLM} non-dict dedup response")
            label = result.get("label")
            if label not in LABELS:
                raise gl.vm.UserError(f"{ERROR_LLM} invalid dedup label")
            try:
                match = int(round(float(str(result.get("match", 0)))))
            except (ValueError, TypeError):
                raise gl.vm.UserError(f"{ERROR_LLM} invalid match number")
            if label == "novel":
                match = 0
            elif match <= start or match > start + len(existing):
                raise gl.vm.UserError(f"{ERROR_LLM} match out of range")
            return {"label": label, "match": match}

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
            # For a duplicate, validators must also point at the same
            # existing claim, not just agree that one exists.
            if leader["label"] == "duplicate":
                return mine["match"] == int(leader["match"])
            return True

        outcome = gl.vm.run_nondet(leader_fn, validator_fn)
        self.checked += u256(1)
        self.last_label = outcome["label"]
        self.last_match = u256(int(outcome["match"]))
        if outcome["label"] == "duplicate":
            self.duplicates_rejected += u256(1)
            return "duplicate"
        return self._append(claim, category, already_counted=True)

    def _append(self, claim: str, category: str, already_counted: bool = False) -> str:
        self.claims.append(claim)
        self.categories.append(category)
        self.submitters.append(str(gl.message.sender_address))
        if not already_counted:
            self.checked += u256(1)
        self.last_label = "novel"
        self.last_match = u256(0)
        return "novel"

    @gl.public.view
    def get_state(self) -> dict:
        return {
            "claims": [self.claims[i] for i in range(len(self.claims))],
            "categories": [self.categories[i] for i in range(len(self.categories))],
            "count": len(self.claims),
            "last_label": self.last_label,
            "last_match": int(self.last_match),
            "checked": int(self.checked),
            "duplicates_rejected": int(self.duplicates_rejected),
        }
