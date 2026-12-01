from agent.metrics import calculate_financial_metrics


def test_calculates_annual_margins_and_growth():
    evidence = {
        "income": {
            "status": "success", "statement_type": "income", "currency": "USD",
            "source": "SEC EDGAR XBRL",
            "data": {
                "Total Revenue": {"2024": 1000, "2025": 1200},
                "Gross Profit": {"2024": 600, "2025": 720},
                "Operating Income": {"2024": 300, "2025": 360},
                "Net Income": {"2024": 200, "2025": 240},
            },
        },
        "balance": {
            "status": "success", "statement_type": "balance",
            "data": {
                "Current Assets": {"2024": 500, "2025": 600},
                "Current Liabilities": {"2024": 250, "2025": 300},
                "Cash And Cash Equivalents": {"2024": 100, "2025": 120},
                "Accounts Receivable": {"2024": 50, "2025": 60},
                "Long Term Debt": {"2024": 100, "2025": 90},
                "Stockholders Equity": {"2024": 500, "2025": 600},
            },
        },
    }
    result = calculate_financial_metrics(evidence)
    assert result["periods"]["2025"]["gross_margin_pct"] == 60.0
    assert result["periods"]["2025"]["revenue_growth_yoy_pct"] == 20.0
    assert result["periods"]["2025"]["current_ratio"] == 2.0
