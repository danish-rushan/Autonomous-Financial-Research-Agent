"""
financial_api.py
Tool to retrieve structured financial data using yfinance (free).
"""

import yfinance as yf
from typing import Dict, Any, Optional


def get_financial_data(ticker: str, statement_type: str = "income", period: str = "annual") -> Dict[str, Any]:
    """
    Retrieve financial statement data for a company.
    
    Args:
        ticker: Stock ticker symbol
        statement_type: 'income', 'balance', 'cashflow'
        period: 'annual' or 'quarterly'
    
    Returns:
        Dictionary with financial data
    """
    try:
        stock = yf.Ticker(ticker)
        
        if statement_type == "income":
            data = stock.income_stmt if period == "annual" else stock.quarterly_income_stmt
        elif statement_type == "balance":
            data = stock.balance_sheet if period == "annual" else stock.quarterly_balance_sheet
        elif statement_type == "cashflow":
            data = stock.cashflow if period == "annual" else stock.quarterly_cashflow
        else:
            return {"error": f"Unknown statement_type: {statement_type}", "status": "failed"}
        
        # Convert to simple dictionary format
        if data is not None and not data.empty:
            # Get the most recent 3 years/quarters
            recent_data = data.iloc[:, :3] if data.shape[1] >= 3 else data
            
            result = {
                "ticker": ticker.upper(),
                "statement_type": statement_type,
                "period": period,
                "data": recent_data.to_dict(),
                "columns": [str(col) for col in recent_data.columns],
                "source": "yfinance",
                "status": "success"
            }
        else:
            result = {
                "ticker": ticker.upper(),
                "statement_type": statement_type,
                "period": period,
                "data": {},
                "error": "No data available",
                "status": "failed"
            }
        
        return result
        
    except Exception as e:
        return {
            "ticker": ticker.upper(),
            "error": str(e),
            "status": "failed"
        }


def get_key_ratios(ticker: str) -> Dict[str, Any]:
    """
    Get key financial ratios and metrics.
    
    Args:
        ticker: Stock ticker symbol
    
    Returns:
        Dictionary with key ratios
    """
    try:
        stock = yf.Ticker(ticker)
        info = stock.info
        
        ratios = {
            "ticker": ticker.upper(),
            "pe_ratio": info.get("trailingPE"),
            "forward_pe": info.get("forwardPE"),
            "peg_ratio": info.get("pegRatio"),
            "price_to_book": info.get("priceToBook"),
            "price_to_sales": info.get("priceToSalesTrailing12Months"),
            "enterprise_value": info.get("enterpriseValue"),
            "profit_margins": info.get("profitMargins"),
            "revenue_growth": info.get("revenueGrowth"),
            "earnings_growth": info.get("earningsGrowth"),
            "return_on_equity": info.get("returnOnEquity"),
            "return_on_assets": info.get("returnOnAssets"),
            "debt_to_equity": info.get("debtToEquity"),
            "current_ratio": info.get("currentRatio"),
            "quick_ratio": info.get("quickRatio"),
            "source": "yfinance",
            "status": "success"
        }
        
        return ratios
        
    except Exception as e:
        return {
            "ticker": ticker.upper(),
            "error": str(e),
            "status": "failed"
        }


# Test when run directly
if __name__ == "__main__":
    print("💰 Testing financial_api tool...")
    print("=" * 50)
    
    # Test income statement
    print("\n📊 Income Statement (MSFT):")
    income = get_financial_data("MSFT", "income", "annual")
    if income["status"] == "success":
        print(f"   Periods: {income['columns']}")
        print(f"   Data keys: {list(income['data'].keys())[:5]}...")
    else:
        print(f"   Error: {income['error']}")
    
    # Test key ratios
    print("\n📈 Key Ratios (MSFT):")
    ratios = get_key_ratios("MSFT")
    if ratios["status"] == "success":
        print(f"   P/E Ratio: {ratios['pe_ratio']:.2f}" if ratios['pe_ratio'] else "   P/E Ratio: N/A")
        print(f"   Profit Margin: {ratios['profit_margins']:.2%}" if ratios['profit_margins'] else "   Profit Margin: N/A")
        print(f"   ROE: {ratios['return_on_equity']:.2%}" if ratios['return_on_equity'] else "   ROE: N/A")
    else:
        print(f"   Error: {ratios['error']}")