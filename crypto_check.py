"""Classify a crypto event against the loaded OA crypto-tax rules.

The catches people miss:
  - a crypto-to-crypto **swap** is a taxable disposal at fair value (no cash needed)
  - **spending** crypto is a disposal too
  - **staking/airdrop rewards** are ordinary income at receipt
A plain **sell** is taxable as well (short/long term); a **buy** is not.

DELIBERATE SCOPE: classification + gain + term, not an exact tax figure (needs
total income, filing status, NIIT, wash-sale nuances). Production leans on the
full OA skill + an agent step; inspect the live skill's approval metadata before relying on outputs.
"""

from __future__ import annotations

from datetime import date


def _is_long_term(acquired: date, sold: date) -> bool:
    """More than one year: the holding period starts the day after acquisition
    (Publication 550), so a purchase on the last day of a month starts on the 1st
    of the next month (Rev. Rul. 66-7, applied in Caspe v. United States,
    694 F.2d 1116 (8th Cir. 1982)). Sold on or after that start date one year
    later is long-term; when it is 29 February in a non-leap year, 1 March."""
    start = date.fromordinal(acquired.toordinal() + 1)
    try:
        threshold = start.replace(year=start.year + 1)
    except ValueError:
        threshold = date(start.year + 1, 3, 1)
    return sold >= threshold


def _holding_period(a: str, b: str) -> tuple[int, bool] | None:
    try:
        acquired, disposed = date.fromisoformat(a), date.fromisoformat(b)
        if disposed < acquired:
            return None
        # Publication 550: compare calendar dates, not a fixed number of days.
        long_term = _is_long_term(acquired, disposed)
        return (disposed - acquired).days, long_term
    except (TypeError, ValueError):
        return None


def check(ev: dict, oa_skill: dict) -> dict:
    rules = oa_skill.get("rules", {})
    base = {"oa_skill": oa_skill.get("slug"), "oa_skill_name": oa_skill.get("name"),
            "tier": oa_skill.get("tier"), "verifier": oa_skill.get("verifier"),
            "approval": oa_skill.get("approval")}
    t = ev["type"]

    if t == "buy":
        return {**base, "status": "info", "headline": "Acquisition — not a taxable event",
                "detail": f"Buying {ev['asset']} with cash isn't taxable; it sets your cost basis (${ev['cost_basis_usd']:,.2f})."}

    if t == "reward":
        return {**base, "status": "warn", "headline": "Staking/airdrop reward — ordinary income",
                "detail": f"${ev['proceeds_usd']:,.2f} of {ev['asset']} is ordinary income at fair value on receipt (and sets basis for a later disposal)."}

    if not ev["is_disposal"]:
        return {**base, "status": "info", "headline": "Non-taxable event", "detail": ""}

    # Disposal: sell / swap / spend
    gain = round(ev["proceeds_usd"] - ev["cost_basis_usd"], 2)
    period = _holding_period(ev.get("acquire_date"), ev.get("date"))
    if period is None:
        term = "unclassified"
        term_note = "Holding period unknown; confirm acquisition and disposal dates"
    else:
        days, long_term = period
        term = "long-term" if long_term else "short-term"
        term_note = f"{term} (held {days} days)"
    sign = "gain" if gain >= 0 else "loss"

    if t == "swap":
        return {**base, "status": "warn",
                "headline": f"Crypto-to-crypto swap is a taxable disposal — ${gain:,.2f} {term} {sign}",
                "detail": f"Swapping {ev['amount']:g} {ev['asset']} for {ev['received']} disposes of the {ev['asset']} at fair value — taxable even though no cash was received. {term_note}."}
    if t == "spend":
        return {**base, "status": "warn",
                "headline": f"Spending crypto is a taxable disposal — ${gain:,.2f} {term} {sign}",
                "detail": f"Paying with {ev['amount']:g} {ev['asset']} disposes of it at fair value — taxable even though it's a purchase. {term_note}."}
    # plain sell
    status = "ok" if gain >= 0 and term == "long-term" else "info"
    return {**base, "status": status,
            "headline": f"Sale — ${gain:,.2f} {term} {sign}",
            "detail": f"Disposed of {ev['amount']:g} {ev['asset']} for ${ev['proceeds_usd']:,.2f}. {term_note}."}
