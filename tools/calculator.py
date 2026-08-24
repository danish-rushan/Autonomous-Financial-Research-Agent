"""
calculator.py
Tool to perform financial calculations.
"""

from typing import Dict, Any, List, Optional


def calculate_growth_rate(current: float, previous: float) -> Dict[str, Any]:
    """
    Calculate year-over-year growth rate.
    """
    try:
        if previous == 0:
            return {"error": "Previous value cannot be zero", "status": "failed"}
        
        growth = (current - previous) / abs(previous)
        return {
            "current": current,
            "previous": previous,
            "growth_rate": growth,
            "growth_percent": round(growth * 100, 2),
            "status": "success"
        }
    except Exception as e:
        return {"error": str(e), "status": "failed"}


def calculate_ratio(numerator: float, denominator: float, ratio_name: str = "ratio") -> Dict[str, Any]:
    """
    Calculate a generic ratio.
    """
    try:
        if denominator == 0:
            return {"error": "Denominator cannot be zero", "status": "failed"}
        
        ratio = numerator / denominator
        return {
            "ratio_name": ratio_name,
            "numerator": numerator,
            "denominator": denominator,
            "ratio": round(ratio, 4),
            "status": "success"
        }
    except Exception as e:
        return {"error": str(e), "status": "failed"}


def calculate_margins(revenue: float, gross_profit: Optional[float] = None, 
                      operating_income: Optional[float] = None,
                      net_income: Optional[float] = None) -> Dict[str, Any]:
    """
    Calculate profit margins.
    """
    try:
        margins = {"revenue": revenue, "status": "success"}
        
        if gross_profit is not None:
            margins["gross_margin"] = round(gross_profit / revenue, 4)
            margins["gross_margin_percent"] = round((gross_profit / revenue) * 100, 2)
        
        if operating_income is not None:
            margins["operating_margin"] = round(operating_income / revenue, 4)
            margins["operating_margin_percent"] = round((operating_income / revenue) * 100, 2)
        
        if net_income is not None:
            margins["net_margin"] = round(net_income / revenue, 4)
            margins["net_margin_percent"] = round((net_income / revenue) * 100, 2)
        
        return margins
        
    except Exception as e:
        return {"error": str(e), "status": "failed"}


def calculate_roe(net_income: float, shareholders_equity: float) -> Dict[str, Any]:
    """
    Calculate Return on Equity.
    """
    return calculate_ratio(net_income, shareholders_equity, "ROE")


def calculate_roa(net_income: float, total_assets: float) -> Dict[str, Any]:
    """
    Calculate Return on Assets.
    """
    return calculate_ratio(net_income, total_assets, "ROA")


# Test when run directly
if __name__ == "__main__":
    print("🧮 Testing calculator tool...")
    print("=" * 50)
    
    # Test growth rate
    print("\n📈 Growth Rate:")
    growth = calculate_growth_rate(120, 100)
    print(f"   120 vs 100: {growth['growth_percent']}%")
    
    # Test margins
    print("\n💰 Profit Margins (Revenue: $1000):")
    margins = calculate_margins(revenue=1000, gross_profit=600, operating_income=300, net_income=250)
    print(f"   Gross Margin: {margins.get('gross_margin_percent')}%")
    print(f"   Operating Margin: {margins.get('operating_margin_percent')}%")
    print(f"   Net Margin: {margins.get('net_margin_percent')}%")
    
    # Test ROE
    print("\n📊 ROE:")
    roe = calculate_roe(net_income=500, shareholders_equity=2000)
    print(f"   ROE: {roe['ratio']:.2%}")