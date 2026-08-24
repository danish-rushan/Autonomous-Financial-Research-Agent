"""
company_profile.py
Tool to retrieve basic company information using yfinance (free).
"""

import yfinance as yf
from typing import Dict, Any


def get_company_profile(ticker: str) -> Dict[str, Any]:
    """
    Retrieve basic company profile information.
    
    Args:
        ticker: Stock ticker symbol (e.g., 'AAPL', 'MSFT', 'TSLA')
    
    Returns:
        Dictionary with company info: name, sector, industry, market cap, etc.
    """
    try:
        # Create a Ticker object
        stock = yf.Ticker(ticker)
        
        # Get company info
        info = stock.info
        
        # Extract key fields (handle missing data gracefully)
        profile = {
            "ticker": ticker.upper(),
            "name": info.get("longName", info.get("shortName", "Unknown")),
            "sector": info.get("sector", "N/A"),
            "industry": info.get("industry", "N/A"),
            "market_cap": info.get("marketCap", None),
            "employees": info.get("fullTimeEmployees", None),
            "website": info.get("website", "N/A"),
            "description": info.get("longBusinessSummary", "No description available."),
            "country": info.get("country", "N/A"),
            "currency": info.get("currency", "USD"),
            "source": "yfinance",
            "status": "success"
        }
        
        return profile
        
    except Exception as e:
        return {
            "ticker": ticker.upper(),
            "error": str(e),
            "status": "failed"
        }


# Test the tool when run directly
if __name__ == "__main__":
    print("🔍 Testing company_profile tool...")
    print("=" * 50)
    
    # Test with Microsoft
    result = get_company_profile("MSFT")
    
    if result["status"] == "success":
        print(f"✅ Company: {result['name']} ({result['ticker']})")
        print(f"   Sector: {result['sector']}")
        print(f"   Industry: {result['industry']}")
        print(f"   Market Cap: ${result['market_cap']:,.0f}" if result['market_cap'] else "   Market Cap: N/A")
        print(f"   Employees: {result['employees']:,}" if result['employees'] else "   Employees: N/A")
        print(f"   Country: {result['country']}")
        print(f"   Website: {result['website']}")
        print(f"\n📝 Description (first 200 chars):")
        print(result['description'][:200] + "...")
    else:
        print(f"❌ Error: {result['error']}")