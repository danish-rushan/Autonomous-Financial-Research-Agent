
"""
company_profile.py
Retrieves basic company information using SEC EDGAR.
Yahoo Finance is not required for this tool.
"""
import gzip
import zlib
import json
import os
from datetime import datetime, timezone
from urllib.request import Request, urlopen


SEC_TICKER_URL = "https://www.sec.gov/files/company_tickers.json"

_ticker_cache = None


def _timestamp():
    return datetime.now(timezone.utc).isoformat()


def _sec_get_json(url):
    """Retrieve and decode JSON from SEC, including compressed responses."""

    user_agent = os.getenv("SEC_USER_AGENT")

    if not user_agent:
        raise ValueError("SEC_USER_AGENT is missing from .env")

    request = Request(
        url,
        headers={
            "User-Agent": user_agent,
            "Accept": "application/json",
            "Accept-Encoding": "gzip, deflate"
        }
    )

    with urlopen(request, timeout=20) as response:
        raw_data = response.read()
        encoding = response.headers.get(
            "Content-Encoding", ""
        ).lower()

    # Handle gzip responses.
    if "gzip" in encoding or raw_data.startswith(b"\x1f\x8b"):
        raw_data = gzip.decompress(raw_data)

    # Handle deflate responses.
    elif "deflate" in encoding:
        try:
            raw_data = zlib.decompress(raw_data)
        except zlib.error:
            raw_data = zlib.decompress(
                raw_data, -zlib.MAX_WBITS
            )

    return json.loads(raw_data.decode("utf-8"))

def _get_ticker_map():
    """Load and cache the SEC ticker-to-CIK mapping."""

    global _ticker_cache

    if _ticker_cache is None:
        raw_data = _sec_get_json(SEC_TICKER_URL)

        _ticker_cache = {}

        for item in raw_data.values():
            ticker = str(item.get("ticker", "")).strip().upper()

            if ticker and item.get("cik_str") is not None:
                _ticker_cache[ticker] = {
                    "cik": int(item["cik_str"]),
                    "name": item.get("title")
                }

    return _ticker_cache


def _format_address(address):
    """Format an SEC business or mailing address."""

    if not isinstance(address, dict):
        return None

    fields = [
        address.get("street1"),
        address.get("street2"),
        address.get("city"),
        address.get("stateOrCountryDescription")
            or address.get("stateOrCountry"),
        address.get("zipCode")
    ]

    parts = [str(item).strip() for item in fields if item]

    return ", ".join(parts) if parts else None


def get_company_profile(ticker: str):
    """Retrieve company profile metadata from SEC EDGAR."""

    ticker = str(ticker or "").strip().upper()

    if not ticker:
        return {
            "status": "failed",
            "error": "Ticker is required."
        }

    try:
        ticker_map = _get_ticker_map()
        company = ticker_map.get(ticker)

        if not company:
            return {
                "ticker": ticker,
                "status": "failed",
                "error": "Ticker not found in SEC company ticker mapping."
            }

        cik = company["cik"]
        padded_cik = f"{cik:010d}"

        submissions_url = (
            f"https://data.sec.gov/submissions/CIK{padded_cik}.json"
        )

        submissions = _sec_get_json(submissions_url)

        business_address = _format_address(
            submissions.get("addresses", {}).get("business", {})
        )
        state_code = submissions.get("stateOfIncorporation")
        state_of_incorporation = (
            "Delaware" if state_code == "DE" else state_code
        )

        mailing_address = _format_address(
            submissions.get("addresses", {}).get("mailing", {})
        )

        return {
            "ticker": ticker,
            "cik": padded_cik,
            "name": submissions.get("name") or company.get("name"),
            "sector": None,
            "industry": submissions.get("sicDescription"),
            "sic": submissions.get("sic"),
            "market_cap": None,
            "employees": None,
            "website": None,
            "description": (
                "Business description not provided by SEC submissions. "
                "Refer to the company's latest annual filing."
            ),
            "state_of_incorporation": state_of_incorporation,
            "business_address": business_address,
            "mailing_address": mailing_address,
            "exchanges": submissions.get("exchanges", []),
            "fiscal_year_end": submissions.get("fiscalYearEnd"),
            "currency": None,
            "source": "SEC EDGAR Submissions",
            "source_url": (
                f"https://www.sec.gov/edgar/browse/?CIK={cik}"
            ),
            "retrieved_at": _timestamp(),
            "status": "success"
        }

    except Exception as error:
        return {
            "ticker": ticker,
            "source": "SEC EDGAR",
            "retrieved_at": _timestamp(),
            "status": "failed",
            "error": str(error)
        }


if __name__ == "__main__":
    from dotenv import load_dotenv

    load_dotenv(".env")

    print("Testing SEC company profile...")

    result = get_company_profile("NVDA")

    for key, value in result.items():
        print(f"{key}: {value}")
