
"""
fact_checker.py
Checks whether a claim agrees with supplied source values.
Does not treat agreement between sources alone as proof.
"""

import math
import re
from typing import Any, Dict, List


def _number(value):
    if isinstance(value, bool) or value is None:
        return None

    if isinstance(value, (int, float)):
        return float(value) if math.isfinite(value) else None

    if isinstance(value, str):
        cleaned = value.strip().replace(",", "").replace("$", "")
        cleaned = cleaned.replace("€", "").replace("£", "").replace("%", "")
        match = re.fullmatch(r"[-+]?\d*\.?\d+", cleaned)
        if match:
            result = float(cleaned)
            return result if math.isfinite(result) else None

    return None
def _claim_number(claim):
    matches = re.findall(
        r"(?<![A-Za-z])[-+]?(?:\d+(?:,\d{3})*(?:\.\d+)?|\.\d+)\s*%?",
        claim
    )

    # Avoid guessing when a claim contains multiple numbers.
    if len(matches) != 1:
        return None

    raw_value = matches[0].strip()
    is_percentage = raw_value.endswith("%")

    number = _number(raw_value)

    if number is None:
        return None

    # Convert percentages to decimal fractions.
    if is_percentage:
        number /= 100

    return number


def fact_check(claim: str, sources: List[Dict[str, Any]]) -> Dict[str, Any]:
    if not claim or not isinstance(claim, str):
        return {"status": "failed", "error": "A valid claim is required."}

    if not isinstance(sources, list) or not sources:
        return {
            "claim": claim,
            "verification_status": "unverified",
            "verified": False,
            "reason": "No source evidence supplied.",
            "evidence_count": 0
        }

    claim_number = _claim_number(claim)
    evidence = []
    valid_values = []

    for source in sources:
        if not isinstance(source, dict):
            continue

        value = source.get("value")

        if value is None:
            continue

        source_name = source.get("source_name", "Unknown source")
        numeric_value = _number(value)

        evidence.append({
            "source_name": source_name,
            "value": value,
            "url": source.get("url"),
            "reporting_period": source.get("reporting_period"),
            "currency": source.get("currency"),
            "unit": source.get("unit")
        })

        if numeric_value is not None:
            valid_values.append(numeric_value)

    if not evidence:
        return {
            "claim": claim,
            "verification_status": "unverified",
            "verified": False,
            "reason": "No usable source values supplied.",
            "evidence_count": 0
        }

    if claim_number is None:
        return {
            "claim": claim,
            "verification_status": "unverified",
            "verified": False,
            "reason": (
                "Automatic numeric verification is not possible for this "
                "textual claim. Requires semantic and source-level review."
            ),
            "evidence_count": len(evidence),
            "evidence": evidence
        }

    if not valid_values:
        return {
            "claim": claim,
            "verification_status": "unverified",
            "verified": False,
            "reason": "The claim is numeric but source values are not.",
            "evidence_count": len(evidence),
            "evidence": evidence
        }

    # Compare the claim against every supplied numeric source value.
    # A 1% tolerance is used only as a preliminary numeric comparison.
    matching = []
    conflicting = []

    for item, number in zip(
        [e for e in evidence if _number(e["value"]) is not None],
        valid_values
    ):
        difference = abs(number - claim_number)
        tolerance = max(abs(claim_number) * 0.01, 0.01)

        if difference <= tolerance:
            matching.append(item)
        else:
            conflicting.append(item)

    if matching and conflicting:
        status = "partial"
        reason = "Sources disagree with the claim or with each other."

    elif matching:
        status = "consistent"
        reason = (
            "Supplied numeric values match the claim within 1% tolerance. "
            "Entity, period, currency and units still require validation."
        )

    else:
        status = "conflict"
        reason = "Supplied source values do not match the claim."

    return {
        "claim": claim,
        "claim_numeric_value": claim_number,
        "verification_status": status,
        "verified": False,
        "reason": reason,
        "evidence_count": len(evidence),
        "matching_sources": matching,
        "conflicting_sources": conflicting,
        "evidence": evidence
    }


if __name__ == "__main__":
    test_sources = [
        {"source_name": "Source A", "value": 100},
        {"source_name": "Source B", "value": 100}
    ]

    print(fact_check("Revenue was 100", test_sources))
    print(fact_check("Revenue was 200", test_sources))
