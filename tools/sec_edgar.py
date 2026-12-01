"""SEC EDGAR helpers for retrieving a company's latest annual filing."""
from __future__ import annotations

import json
import os
from datetime import datetime, timezone
from urllib.request import Request, urlopen

SEC_TICKERS_URL = "https://www.sec.gov/files/company_tickers.json"


def _headers():
    agent = os.getenv("SEC_USER_AGENT", "").strip()
    if not agent or "@" not in agent:
        raise RuntimeError("Set SEC_USER_AGENT in .env to an identifying value with a contact email.")
    return {"User-Agent": agent, "Accept-Encoding": "identity", "Host": "www.sec.gov"}


def _get_json(url: str):
    req = Request(url, headers={**_headers(), "Host": "www.sec.gov"})
    with urlopen(req, timeout=25) as response:
        return json.loads(response.read().decode("utf-8"))


def get_latest_10k_document(ticker: str) -> dict:
    """Return the primary document URL and metadata for the latest 10-K."""
    ticker = str(ticker or "").strip().upper()
    if not ticker:
        return {"status": "failed", "error": "Ticker is required."}
    try:
        mapping = _get_json(SEC_TICKERS_URL)
        match = next((x for x in mapping.values() if str(x.get("ticker", "")).upper() == ticker), None)
        if not match:
            return {"status": "failed", "ticker": ticker, "error": "Ticker not found in SEC mapping."}
        cik_int = int(match["cik_str"])
        cik = str(cik_int).zfill(10)
        submissions_url = f"https://data.sec.gov/submissions/CIK{cik}.json"
        req = Request(submissions_url, headers={**_headers(), "Host": "data.sec.gov"})
        with urlopen(req, timeout=25) as response:
            submissions = json.loads(response.read().decode("utf-8"))
        recent = submissions.get("filings", {}).get("recent", {})
        forms = recent.get("form", [])
        accession_numbers = recent.get("accessionNumber", [])
        filing_dates = recent.get("filingDate", [])
        report_dates = recent.get("reportDate", [])
        primary_docs = recent.get("primaryDocument", [])
        for i, form in enumerate(forms):
            if form not in ("10-K", "10-K/A"):
                continue
            accession = accession_numbers[i]
            accession_compact = accession.replace("-", "")
            primary = primary_docs[i]
            url = f"https://www.sec.gov/Archives/edgar/data/{cik_int}/{accession_compact}/{primary}"
            return {
                "status": "success", "ticker": ticker, "company_name": submissions.get("name"),
                "cik": cik, "form": form, "filing_date": filing_dates[i],
                "report_date": report_dates[i] if i < len(report_dates) else None,
                "accession_number": accession, "document_name": primary,
                "document_url": url, "source": "SEC EDGAR",
                "retrieved_at": datetime.now(timezone.utc).isoformat(),
            }
        return {"status": "failed", "ticker": ticker, "error": "No 10-K filing found in recent SEC submissions."}
    except Exception as exc:
        return {"status": "failed", "ticker": ticker, "error": str(exc)}
