"""Peer ratio comparison using explicitly supplied public-company tickers."""
from datetime import datetime, timezone
from typing import List

from tools.financial_api import get_key_ratios


def compare_peer_ratios(tickers: List[str]) -> dict:
    """Fetch the same current ratio snapshot for each supplied ticker.

    This tool does not guess competitors. The caller must supply the peer tickers.
    """
    if not isinstance(tickers, list) or not tickers:
        return {"status": "failed", "error": "Provide a non-empty list of peer ticker symbols."}
    normalized = list(dict.fromkeys(str(t).strip().upper() for t in tickers if str(t).strip()))
    if not normalized or len(normalized) > 8:
        return {"status": "failed", "error": "Provide between 1 and 8 valid ticker symbols."}
    results = []
    for ticker in normalized:
        result = get_key_ratios(ticker)
        results.append(result)
    successful = sum(1 for item in results if item.get("status") == "success")
    return {
        "status": "success" if successful else "partial",
        "comparison_type": "current market ratio snapshot; not annual-period comparable by default",
        "tickers_requested": normalized,
        "companies": results,
        "source": "Yahoo Finance via yfinance",
        "retrieved_at": datetime.now(timezone.utc).isoformat(),
        "note": "Only supplied tickers are compared. Ratios may reflect different update times and should not be treated as audited annual figures.",
    }
