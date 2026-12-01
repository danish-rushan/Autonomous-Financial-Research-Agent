"""
financial_api.py

Financial statement retrieval for ARA.
Primary source: SEC EDGAR Company Facts (annual US-GAAP/IFRS facts).
Fallback: Yahoo Finance through yfinance.

The public function names and return structure remain compatible with the
existing ToolRegistry: get_financial_data() and get_key_ratios().
"""

from datetime import datetime, timezone
from functools import lru_cache
import json
import os
import re
from typing import Dict, Any, Optional, Tuple
from urllib.error import HTTPError, URLError
from urllib.request import Request, urlopen

import yfinance as yf


SEC_TICKERS_URL = "https://www.sec.gov/files/company_tickers.json"
SEC_COMPANYFACTS_URL = "https://data.sec.gov/api/xbrl/companyfacts/CIK{cik}.json"
SEC_FORMS = {"10-K", "10-K/A", "20-F", "20-F/A", "40-F", "40-F/A"}


def _timestamp():
    return datetime.now(timezone.utc).isoformat()


def _safe_number(value):
    """Convert numeric values safely without inventing missing data."""
    try:
        if value is None:
            return None
        number = float(value)
        if number != number or number in (float("inf"), float("-inf")):
            return None
        return number
    except (TypeError, ValueError):
        return None


def _sec_user_agent():
    """SEC requires an identifying User-Agent with contact information."""
    return os.getenv("SEC_USER_AGENT", "").strip()


def _sec_get_json(url: str) -> dict:
    user_agent = _sec_user_agent()
    if not user_agent or "@" not in user_agent:
        raise RuntimeError(
            "SEC_USER_AGENT is missing or has no contact email. Add "
            "SEC_USER_AGENT=ARA/1.0 your_email@example.com to the project .env file."
        )

    request = Request(
        url,
        headers={
            "User-Agent": user_agent,
            "Accept": "application/json",
        },
        method="GET",
    )
    with urlopen(request, timeout=15) as response:
        return json.loads(response.read().decode("utf-8"))


@lru_cache(maxsize=1)
def _load_sec_ticker_map() -> dict:
    """Download SEC's ticker-to-CIK mapping once per process."""
    payload = _sec_get_json(SEC_TICKERS_URL)
    result = {}
    for company in payload.values():
        ticker = str(company.get("ticker", "")).strip().upper()
        cik = company.get("cik_str")
        if ticker and cik:
            result[ticker] = str(int(cik)).zfill(10)
    return result


@lru_cache(maxsize=16)
def _load_company_facts(cik: str) -> dict:
    """Download and cache one company's SEC companyfacts response."""
    return _sec_get_json(SEC_COMPANYFACTS_URL.format(cik=cik))


# Standard XBRL tags used by common US public-company filings. The code tries
# alternatives because companies do not always use exactly the same valid tag.
SEC_TAGS = {
    "income": {
        "Total Revenue": [
            "RevenueFromContractWithCustomerExcludingAssessedTax",
            "SalesRevenueNet",
            "Revenues",
            "RevenueFromContractWithCustomerIncludingAssessedTax",
            "SalesRevenueGoodsNet",
        ],
        "Cost Of Revenue": [
            "CostOfRevenue",
            "CostOfGoodsAndServicesSold",
            "CostOfGoodsSold",
        ],
        "Gross Profit": ["GrossProfit"],
        "Operating Expense": ["OperatingExpenses"],
        "Research And Development": ["ResearchAndDevelopmentExpense"],
        "Selling General And Administration": ["SellingGeneralAndAdministrativeExpense"],
        "Operating Income": ["OperatingIncomeLoss"],
        "Net Income": ["NetIncomeLoss", "ProfitLoss"],
        "Diluted EPS": ["EarningsPerShareDiluted"],
        "Basic EPS": ["EarningsPerShareBasic"],
    },
    "balance": {
        "Cash And Cash Equivalents": [
            "CashAndCashEquivalentsAtCarryingValue",
            "CashCashEquivalentsRestrictedCashAndRestrictedCashEquivalents",
        ],
        "Short Term Investments": ["ShortTermInvestments"],
        "Accounts Receivable": ["AccountsReceivableNetCurrent"],
        "Inventory": ["InventoryNet"],
        "Current Assets": ["AssetsCurrent"],
        "Total Assets": ["Assets"],
        "Current Liabilities": ["LiabilitiesCurrent"],
        "Total Liabilities": ["Liabilities"],
        "Short Term Debt": ["ShortTermBorrowings", "ShortTermDebtCurrent"],
        "Long Term Debt": ["LongTermDebtNoncurrent", "LongTermDebt"],
        "Stockholders Equity": [
            "StockholdersEquity",
            "StockholdersEquityIncludingPortionAttributableToNoncontrollingInterest",
        ],
    },
    "cashflow": {
        "Operating Cash Flow": ["NetCashProvidedByUsedInOperatingActivities"],
        "Capital Expenditure": ["PaymentsToAcquirePropertyPlantAndEquipment"],
        "Investing Cash Flow": ["NetCashProvidedByUsedInInvestingActivities"],
        "Financing Cash Flow": ["NetCashProvidedByUsedInFinancingActivities"],
        "Depreciation And Amortization": ["DepreciationDepletionAndAmortization"],
        "Share Based Compensation": ["ShareBasedCompensation"],
    },
}


SEC_ANCHOR_TAGS = {
    "income": SEC_TAGS["income"]["Total Revenue"],
    "balance": SEC_TAGS["balance"]["Total Assets"],
    "cashflow": SEC_TAGS["cashflow"]["Operating Cash Flow"],
}


def _choose_sec_unit(units: dict, metric_name: str) -> Optional[Tuple[str, list]]:
    """Choose a currency unit for amounts or a per-share unit for EPS."""
    if not isinstance(units, dict) or not units:
        return None

    if "EPS" in metric_name:
        choices = [u for u in units if "/" in u or "per" in u.lower()]
        if choices:
            preferred = next((u for u in choices if u.upper().startswith("USD")), choices[0])
            return preferred, units[preferred]
        return None

    currency_units = [u for u in units if re.fullmatch(r"[A-Z]{3}", u)]
    if not currency_units:
        return None
    preferred = "USD" if "USD" in currency_units else currency_units[0]
    return preferred, units[preferred]


def _valid_sec_fact(item: dict, statement_type: str) -> bool:
    """Keep annual filing facts and exclude quarter/YTD facts."""
    if item.get("form") not in SEC_FORMS:
        return False

    fiscal_period = item.get("fp")
    if fiscal_period and fiscal_period != "FY":
        return False

    end = item.get("end")
    if not end:
        return False

    # Balance-sheet facts are point-in-time facts (no start date).
    if statement_type == "balance":
        return not item.get("start")

    start = item.get("start")
    if not start:
        return False
    try:
        days = (
            datetime.strptime(end, "%Y-%m-%d")
            - datetime.strptime(start, "%Y-%m-%d")
        ).days
    except ValueError:
        return False

    # Allows 52/53-week fiscal years while excluding quarterly and YTD facts.
    return 300 <= days <= 400


def _records_for_tag(companyfacts: dict, tag: str, metric_name: str, statement_type: str) -> list:
    facts = companyfacts.get("facts", {}).get("us-gaap", {})
    concept = facts.get(tag)
    if not concept:
        return []

    chosen_unit = _choose_sec_unit(concept.get("units", {}), metric_name)
    if not chosen_unit:
        return []

    _, raw_records = chosen_unit
    records = [
        item for item in raw_records
        if _valid_sec_fact(item, statement_type) and _safe_number(item.get("val")) is not None
    ]

    # If the same fiscal date appears in multiple filings, use the latest filing.
    records.sort(key=lambda x: x.get("filed", ""), reverse=True)
    by_end = {}
    for item in records:
        by_end.setdefault(item["end"], item)
    return list(by_end.values())


def _get_sec_statement(ticker: str, statement_type: str) -> Optional[dict]:
    """Return a normalized SEC annual statement, or None when unavailable."""
    ticker_map = _load_sec_ticker_map()
    cik = ticker_map.get(ticker.upper())
    if not cik:
        return None

    companyfacts = _load_company_facts(cik)
    anchor_periods = set()

    for anchor_tag in SEC_ANCHOR_TAGS[statement_type]:
        anchor_records = _records_for_tag(
            companyfacts, anchor_tag, "Total Revenue", statement_type
        )

        anchor_periods.update(
            item["end"]
            for item in anchor_records
            if item.get("end")
        )

    periods = sorted(anchor_periods, reverse=True)[:3]

    if not periods:
        return None

    statement_data = {}
    source_tags = {}
    all_units = set()

    for metric_name, candidate_tags in SEC_TAGS[statement_type].items():
        best_records = []
        best_tag = None
        best_unit = None

        for tag in candidate_tags:
            records = _records_for_tag(companyfacts, tag, metric_name, statement_type)
            matched = [item for item in records if item.get("end") in periods]
            if len(matched) > len(best_records):
                best_records = matched
                best_tag = tag
                concept = companyfacts.get("facts", {}).get("us-gaap", {}).get(tag, {})
                chosen = _choose_sec_unit(concept.get("units", {}), metric_name)
                best_unit = chosen[0] if chosen else None

        if best_records:
            statement_data[metric_name] = {
                item["end"]: _safe_number(item.get("val"))
                for item in best_records
            }
            source_tags[metric_name] = best_tag
            if best_unit:
                all_units.add(best_unit)

    if not statement_data:
        return None

    currency_units = [u for u in all_units if re.fullmatch(r"[A-Z]{3}", u)]
    currency = "USD" if "USD" in currency_units else (
        currency_units[0] if currency_units else None
    )

    expected_count = len(SEC_TAGS[statement_type])
    status = "success" if len(statement_data) >= min(3, expected_count) else "partial"

    return {
        "ticker": ticker.upper(),
        "statement_type": statement_type,
        "period": "annual",
        "reporting_periods": periods,
        "currency": currency,
        "unit": currency or "as reported by SEC XBRL",
        "data": statement_data,
        "source_tags": source_tags,
        "source": "SEC EDGAR Company Facts (XBRL)",
        "source_url": SEC_COMPANYFACTS_URL.format(cik=cik),
        "retrieved_at": _timestamp(),
        "status": status,
    }


def _get_yfinance_statement(ticker: str, statement_type: str, period: str) -> dict:
    """Existing yfinance retrieval retained as a fallback."""
    stock = yf.Ticker(ticker)
    statement_map = {
        "income": stock.income_stmt if period == "annual" else stock.quarterly_income_stmt,
        "balance": stock.balance_sheet if period == "annual" else stock.quarterly_balance_sheet,
        "cashflow": stock.cashflow if period == "annual" else stock.quarterly_cashflow,
    }
    data = statement_map[statement_type]

    if data is None or data.empty:
        raise RuntimeError("No financial statement data available from Yahoo Finance.")

    recent_data = data.iloc[:, :3]
    formatted_data = {}
    for metric in recent_data.index:
        metric_name = str(metric)
        formatted_data[metric_name] = {}
        for date in recent_data.columns:
            formatted_data[metric_name][date.strftime("%Y-%m-%d")] = _safe_number(
                recent_data.loc[metric, date]
            )

    try:
        currency = (stock.fast_info or {}).get("currency")
    except Exception:
        currency = None

    reporting_periods = [date.strftime("%Y-%m-%d") for date in recent_data.columns]
    return {
        "ticker": ticker,
        "statement_type": statement_type,
        "period": period,
        "reporting_periods": reporting_periods,
        "currency": currency,
        "unit": "currency units as reported by yfinance",
        "data": formatted_data,
        "source": "Yahoo Finance via yfinance (fallback)",
        "source_url": f"https://finance.yahoo.com/quote/{ticker}/financials/",
        "retrieved_at": _timestamp(),
        "status": "success",
    }


def get_financial_data(
    ticker: str,
    statement_type: str = "income",
    period: str = "annual",
) -> Dict[str, Any]:
    """Retrieve the latest three annual SEC periods, with yfinance fallback."""
    ticker = str(ticker or "").strip().upper()

    if not ticker:
        return {"status": "failed", "error": "Ticker is required."}
    if statement_type not in ("income", "balance", "cashflow"):
        return {"ticker": ticker, "status": "failed", "error": f"Unknown statement_type: {statement_type}"}
    if period not in ("annual", "quarterly"):
        return {"ticker": ticker, "status": "failed", "error": f"Unknown period: {period}"}

    sec_error = None
    # SEC companyfacts is the primary source for annual statements.
    if period == "annual":
        try:
            sec_result = _get_sec_statement(ticker, statement_type)
            if sec_result:
                return sec_result
            sec_error = "SEC EDGAR did not return standardized facts for this ticker/statement."
        except (HTTPError, URLError, TimeoutError, RuntimeError, ValueError, KeyError) as error:
            sec_error = f"SEC EDGAR unavailable: {error}"
        except Exception as error:
            sec_error = f"SEC EDGAR error: {error}"

    # Quarterly statements and SEC failures use the existing Yahoo fallback.
    try:
        result = _get_yfinance_statement(ticker, statement_type, period)
        if sec_error:
            result["fallback_reason"] = sec_error
        return result
    except Exception as yahoo_error:
        errors = []
        if sec_error:
            errors.append(sec_error)
        errors.append(f"Yahoo Finance fallback unavailable: {yahoo_error}")
        return {
            "ticker": ticker,
            "statement_type": statement_type,
            "period": period,
            "reporting_periods": [],
            "data": {},
            "retrieved_at": _timestamp(),
            "source": "SEC EDGAR / Yahoo Finance",
            "status": "failed",
            "error": " | ".join(errors),
        }


def _ratio_units():
    return {
        "pe_ratio": "times",
        "forward_pe": "times",
        "peg_ratio": "times",
        "price_to_book": "times",
        "price_to_sales": "times",
        "enterprise_value": "currency units",
        "market_cap": "currency units",
        "profit_margins": "decimal (0.10 = 10%)",
        "revenue_growth": "decimal (1.032 = 103.2%)",
        "earnings_growth": "decimal (1.077 = 107.7%)",
        "return_on_equity": "decimal (0.15 = 15%)",
        "return_on_assets": "decimal (0.08 = 8%)",
        "debt_to_equity": "as reported by Yahoo Finance; do not assume percentage",
        "current_ratio": "times",
        "quick_ratio": "times",
    }


def get_key_ratios(ticker: str) -> Dict[str, Any]:
    """Retrieve market ratios from Yahoo; return partial rather than stop research."""
    ticker = str(ticker or "").strip().upper()
    if not ticker:
        return {"status": "failed", "error": "Ticker is required."}

    ratio_fields = {
        "pe_ratio": "trailingPE",
        "forward_pe": "forwardPE",
        "peg_ratio": "pegRatio",
        "price_to_book": "priceToBook",
        "price_to_sales": "priceToSalesTrailing12Months",
        "enterprise_value": "enterpriseValue",
        "profit_margins": "profitMargins",
        "revenue_growth": "revenueGrowth",
        "earnings_growth": "earningsGrowth",
        "return_on_equity": "returnOnEquity",
        "return_on_assets": "returnOnAssets",
        "debt_to_equity": "debtToEquity",
        "current_ratio": "currentRatio",
        "quick_ratio": "quickRatio",
    }

    try:
        stock = yf.Ticker(ticker)
        info = stock.info or {}
        ratios = {name: _safe_number(info.get(field)) for name, field in ratio_fields.items()}
        has_values = any(value is not None for value in ratios.values())

        ratios.update({
            "ticker": ticker,
            "company_name": info.get("longName") or info.get("shortName"),
            "currency": info.get("currency"),
            "market_cap": _safe_number(info.get("marketCap")),
            "fiscal_year_end": info.get("lastFiscalYearEnd"),
            "source": "Yahoo Finance via yfinance",
            "source_url": f"https://finance.yahoo.com/quote/{ticker}/key-statistics/",
            "retrieved_at": _timestamp(),
            "status": "success" if has_values else "partial",
            "metric_units": _ratio_units(),
        })
        if not has_values:
            ratios["error"] = "Yahoo Finance returned no ratio values; financial statement research can continue."
        return ratios

    except Exception as error:
        # Keep the schema stable and let the main research workflow continue.
        return {
            **{name: None for name in ratio_fields},
            "ticker": ticker,
            "company_name": None,
            "currency": None,
            "market_cap": None,
            "fiscal_year_end": None,
            "source": "Yahoo Finance via yfinance",
            "source_url": f"https://finance.yahoo.com/quote/{ticker}/key-statistics/",
            "retrieved_at": _timestamp(),
            "status": "partial",
            "metric_units": _ratio_units(),
            "error": f"Market ratios unavailable; continuing without them: {error}",
        }


if __name__ == "__main__":
    print("Testing financial API...")
    print("Annual income statement:")
    print(json.dumps(get_financial_data("NVDA", "income", "annual"), indent=2))
    print("Key ratios:")
    print(json.dumps(get_key_ratios("NVDA"), indent=2))
