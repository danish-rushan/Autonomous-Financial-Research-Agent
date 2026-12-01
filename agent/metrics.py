"""Deterministic financial metric calculations used by ARA."""

def calculate_financial_metrics(research_data):
    """Calculate annual financial metrics deterministically from SEC evidence."""

    statements = {}

    for result in research_data.values():
        if not isinstance(result, dict):
            continue

        if (
            result.get("status") in ("success", "partial")
            and result.get("statement_type")
        ):
            statements[result["statement_type"]] = result

    income = statements.get("income", {})
    balance = statements.get("balance", {})
    cashflow = statements.get("cashflow", {})

    income_data = income.get("data", {})
    balance_data = balance.get("data", {})
    cashflow_data = cashflow.get("data", {})

    def get_value(data, metric, period):
        value = data.get(metric, {}).get(period)

        if isinstance(value, (int, float)):
            return float(value)

        return None

    revenue_data = income_data.get("Total Revenue", {})

    periods = sorted(revenue_data.keys())

    calculated = {
        "currency": income.get("currency"),
        "source": income.get("source"),
        "periods": {},
        "definitions": {
            "gross_margin": "Gross Profit / Revenue",
            "operating_margin": "Operating Income / Revenue",
            "net_margin": "Net Income / Revenue",
            "current_ratio": "Current Assets / Current Liabilities",
            "cash_receivables_ratio": (
                "(Cash + Accounts Receivable) / Current Liabilities. "
                "This is a proxy, not the standardized quick ratio."
            ),
            "long_term_debt_to_equity": (
                "Long-term Debt / Stockholders Equity. "
                "Does not include current debt."
            )
        }
    }

    for index, period in enumerate(periods):

        revenue = get_value(income_data, "Total Revenue", period)
        gross_profit = get_value(income_data, "Gross Profit", period)
        operating_income = get_value(income_data, "Operating Income", period)
        net_income = get_value(income_data, "Net Income", period)

        metrics = {
            "revenue_usd": revenue,
            "gross_profit_usd": gross_profit,
            "operating_income_usd": operating_income,
            "net_income_usd": net_income
        }

        if revenue:
            for name, value in [
                ("gross_margin_pct", gross_profit),
                ("operating_margin_pct", operating_income),
                ("net_margin_pct", net_income)
            ]:
                if value is not None:
                    metrics[name] = round(value / revenue * 100, 2)

        if index > 0:
            previous_period = periods[index - 1]
            previous_revenue = get_value(
                income_data, "Total Revenue", previous_period
            )

            previous_income = get_value(
                income_data, "Net Income", previous_period
            )

            if revenue is not None and previous_revenue:
                metrics["revenue_growth_yoy_pct"] = round(
                    (revenue / previous_revenue - 1) * 100, 2
                )

            if net_income is not None and previous_income:
                metrics["net_income_growth_yoy_pct"] = round(
                    (net_income / previous_income - 1) * 100, 2
                )

        current_assets = get_value(
            balance_data, "Current Assets", period
        )
        current_liabilities = get_value(
            balance_data, "Current Liabilities", period
        )

        cash = get_value(
            balance_data, "Cash And Cash Equivalents", period
        )
        receivables = get_value(
            balance_data, "Accounts Receivable", period
        )

        long_term_debt = get_value(
            balance_data, "Long Term Debt", period
        )
        equity = get_value(
            balance_data, "Stockholders Equity", period
        )
        metrics.update({
            "current_assets_usd": current_assets,
            "current_liabilities_usd": current_liabilities,
            "total_assets_usd": get_value(
                balance_data, "Total Assets", period
            ),
            "total_liabilities_usd": get_value(
                balance_data, "Total Liabilities", period
            ),
            "stockholders_equity_usd": equity,
            "long_term_debt_usd": long_term_debt,
            "cash_and_cash_equivalents_usd": cash,
            "accounts_receivable_usd": receivables,
            "inventory_usd": get_value(
                balance_data, "Inventory", period
            ),
            "capital_expenditure_usd": get_value(
                cashflow_data, "Capital Expenditure", period
            )
        })

        if current_assets is not None and current_liabilities:
            metrics["current_ratio"] = round(
                current_assets / current_liabilities, 3
            )

        if (
            cash is not None
            and receivables is not None
            and current_liabilities
        ):
            metrics["cash_receivables_ratio"] = round(
                (cash + receivables) / current_liabilities, 3
            )

        if long_term_debt is not None and equity:
            metrics["long_term_debt_to_equity_pct"] = round(
                long_term_debt / equity * 100, 2
            )

        operating_cash_flow = get_value(
            cashflow_data, "Operating Cash Flow", period
        )

        if operating_cash_flow is not None:
            metrics["operating_cash_flow_usd"] = operating_cash_flow

            if revenue:
                metrics["operating_cash_flow_margin_pct"] = round(
                    operating_cash_flow / revenue * 100, 2
                )

        metrics["investing_cash_flow_usd"] = get_value(
            cashflow_data, "Investing Cash Flow", period
        )

        metrics["financing_cash_flow_usd"] = get_value(
            cashflow_data, "Financing Cash Flow", period
        )

        calculated["periods"][period] = metrics

    return calculated

