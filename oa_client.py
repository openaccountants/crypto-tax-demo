"""OpenAccountants MCP client.

JSON-RPC 2.0 to https://www.openaccountants.com/api/mcp. The MCP requires auth on
tool calls (OA_MCP_TOKEN) for live mode; without one it returns bundled sample
responses that mirror the live shape so the demo runs end to end.

  - start(intent, jurisdiction)  -> which skill governs the question
  - get_skill(slug)              -> crypto-tax rules, tier, and per-skill approval metadata
                                    (status: "approved" | "not_yet_approved", label,
                                    and accountant object when approved)
"""

from __future__ import annotations

import json
import os
import urllib.request
import urllib.error

MCP_URL = os.environ.get("OA_MCP_URL", "https://www.openaccountants.com/api/mcp")
MCP_TOKEN = os.environ.get("OA_MCP_TOKEN")


class OAClient:
    def __init__(self, token: str | None = MCP_TOKEN, url: str = MCP_URL):
        self.token, self.url, self._id = token, url, 0

    @property
    def live(self) -> bool:
        return bool(self.token)

    def start(self, intent: str, jurisdiction: str) -> dict:
        if not self.live:
            return _MOCK_START.get(jurisdiction.upper(), _MOCK_START["_DEFAULT"])
        return self._call("start", {"intent": intent, "jurisdiction": jurisdiction})

    def get_skill(self, slug: str) -> dict:
        if not self.live:
            return _MOCK_SKILL.get(slug, _MOCK_SKILL["_DEFAULT"])
        return self._call("get_skill", {"slug": slug})

    def _call(self, tool: str, arguments: dict) -> dict:
        self._id += 1
        body = json.dumps({"jsonrpc": "2.0", "id": self._id, "method": "tools/call",
                           "params": {"name": tool, "arguments": arguments}}).encode()
        headers = {"Content-Type": "application/json", "Accept": "application/json"}
        if self.token:
            headers["Authorization"] = f"Bearer {self.token}"  # scheme TBD; swap if OA uses apikey
        req = urllib.request.Request(self.url, data=body, headers=headers)
        try:
            with urllib.request.urlopen(req, timeout=30) as resp:
                payload = json.load(resp)
        except urllib.error.HTTPError as e:
            raise RuntimeError(f"OA MCP HTTP {e.code}: {e.read().decode()[:300]}") from e
        if "error" in payload and payload["error"]:
            raise RuntimeError(f"OA MCP error: {payload['error']}")
        result = payload.get("result", {})
        if isinstance(result.get("structuredContent"), (dict, list)):
            return result["structuredContent"]
        return json.loads((result.get("content") or [{}])[0].get("text", "{}"))


def format_trust(meta: dict, *, live: bool) -> str:
    """Format skill attribution, keeping sample fixtures separate from live approval."""
    if not live:
        return "bundled sample fixture, not accountant sign-off"
    tier = meta.get("tier")
    prefix = f"tier {tier}, " if tier is not None else ""
    approval = meta.get("approval")
    if isinstance(approval, dict):
        if approval.get("status") == "approved":
            accountant = approval.get("accountant")
            name = (accountant.get("name") if isinstance(accountant, dict) else accountant) or ""
            name = name.strip() if isinstance(name, str) else ""
            if name:
                return f"{prefix}approved by {name}"
        return f"{prefix}live skill, not yet accountant-approved"
    verifier = meta.get("verifier")
    if isinstance(verifier, str) and verifier.strip():
        return f"{prefix}approved by {verifier.strip()}"
    return f"{prefix}live skill, not yet accountant-approved"


# --- Bundled sample responses (mirror live MCP shape) ----------------------
# Illustrative fixtures only — mock responses carry no accountant sign-off.
# Live, every value (including per-skill approval metadata) comes from get_skill.

_SAMPLE_APPROVAL = {
    "status": "sample_fixture",
    "label": "bundled sample fixture, not live accountant sign-off",
    "accountant": None,
}

_MOCK_START = {
    "US": {"jurisdiction": "US", "skills_to_load": ["us-crypto-tax"],
           "next_action": "Load the skill, then classify each crypto event."},
    "_DEFAULT": {"jurisdiction": "US", "skills_to_load": ["us-crypto-tax"],
                 "next_action": "Load the skill, then classify each crypto event."},
}

_MOCK_SKILL = {
    "us-crypto-tax": {
        "slug": "us-crypto-tax",
        "name": "US crypto tax (disposals & income, 2025)",
        "jurisdiction": "US", "tier": 1, "verifier": None,
        "approval": dict(_SAMPLE_APPROVAL),
        "tax_year": 2025,
        "rules": {
            # Illustrative — production reads these from the skill.
            "taxable_disposals": ["sell", "swap", "spend"],   # crypto-to-crypto AND spending are disposals
            "swap_is_disposal": True,    # IRS treats crypto-to-crypto as a sale at FMV
            "spend_is_disposal": True,   # paying with crypto is a disposal
            "rewards_are_income": True,  # staking/airdrop = ordinary income at FMV on receipt
        },
        "source": "https://www.openaccountants.com/skills/us-crypto-tax",
    },
    "_DEFAULT": {"slug": "us-crypto-tax", "name": "Crypto tax",
                 "jurisdiction": "US", "tier": 2, "verifier": None,
                 "approval": dict(_SAMPLE_APPROVAL), "rules": {},
                 "source": "https://www.openaccountants.com/skills"},
}
