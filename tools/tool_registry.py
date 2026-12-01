"""
tool_registry.py
Central registry of all tools available to the agent.
"""

from typing import Dict, Any, Callable
import json

# Import all working tools
from tools.company_profile import get_company_profile
from tools.financial_api import get_financial_data, get_key_ratios
from tools.web_search import web_search
from tools.news_sentiment import get_news_sentiment
from tools.calculator import calculate_growth_rate, calculate_margins, calculate_roe
from tools.report_gen import generate_report
from tools.fact_checker import fact_check
from tools.vector_db_search import search_sec_filings
from tools.peer_comparison import compare_peer_ratios


class ToolRegistry:
    """
    Central catalog of all tools the agent can use.
    """
    
    def __init__(self):
        self.tools: Dict[str, Dict[str, Any]] = {}
        self._register_all_tools()
    
    def _register_all_tools(self):
        """Register all available tools with their metadata."""
        
        self.tools["company_profile"] = {
            "name": "company_profile",
            "description": "Retrieve basic company information including name, sector, industry, market cap, employees, and business description. Use this when you need an overview of a company.",
            "function": get_company_profile,
            "parameters": {
                "type": "object",
                "properties": {
                    "ticker": {
                        "type": "string",
                        "description": "Stock ticker symbol (e.g., AAPL, MSFT, TSLA)"
                    }
                },
                "required": ["ticker"]
            }
        }
        
        self.tools["financial_data"] = {
            "name": "financial_data",
            "description": "Retrieve structured financial statements (income statement, balance sheet, cash flow). Use this when you need specific financial metrics.",
            "function": get_financial_data,
            "parameters": {
                "type": "object",
                "properties": {
                    "ticker": {"type": "string", "description": "Stock ticker symbol"},
                    "statement_type": {"type": "string", "enum": ["income", "balance", "cashflow"], "description": "Type of financial statement"},
                    "period": {"type": "string", "enum": ["annual", "quarterly"], "description": "Reporting period"}
                },
                "required": ["ticker"]
            }
        }
        
        self.tools["key_ratios"] = {
            "name": "key_ratios",
            "description": "Get key financial ratios including P/E, profit margins, ROE, ROA. Use this for quick financial health assessment.",
            "function": get_key_ratios,
            "parameters": {
                "type": "object",
                "properties": {
                    "ticker": {"type": "string", "description": "Stock ticker symbol"}
                },
                "required": ["ticker"]
            }
        }
        
        self.tools["web_search"] = {
            "name": "web_search",
            "description": "Search the web for current news and analysis. Use this for recent developments not in financial databases.",
            "function": web_search,
            "parameters": {
                "type": "object",
                "properties": {
                    "query": {"type": "string", "description": "Search query"},
                    "num_results": {"type": "integer", "description": "Number of results (default: 5)"}
                },
                "required": ["query"]
            }
        }
        
        self.tools["news_sentiment"] = {
            "name": "news_sentiment",
            "description": "Fetch recent news articles and analyze their sentiment. Use this to gauge market sentiment about a company.",
            "function": get_news_sentiment,
            "parameters": {
                "type": "object",
                "properties": {
                    "query": {"type": "string", "description": "Company name or topic"},
                    "num_articles": {"type": "integer", "description": "Number of articles (default: 5)"}
                },
                "required": ["query"]
            }
        }
        
        self.tools["calculator"] = {
            "name": "calculator",
            "description": "Perform financial calculations including growth rates, profit margins, ROE. Use this when you need to compute derived metrics.",
            "function": self._calculator_router,
            "parameters": {
                "type": "object",
                "properties": {
                    "calculation_type": {"type": "string", "enum": ["growth_rate", "margins", "roe"], "description": "Type of calculation"},
                    "inputs": {"type": "object", "description": "Input values for calculation"}
                },
                "required": ["calculation_type", "inputs"]
            }
        }
        
        self.tools["report_generator"] = {
            "name": "report_generator",
            "description": "Format research findings into a structured markdown report. Use this as the FINAL step to compile all findings.",
            "function": generate_report,
            "parameters": {
                "type": "object",
                "properties": {
                    "template": {"type": "string", "enum": ["company_profile", "earnings_analysis", "risk_assessment", "full_report"], "description": "Report template type"},
                    "sections": {"type": "object", "description": "Report content sections"},
                    "sources": {"type": "array", "description": "List of sources used"}
                },
                "required": ["template", "sections"]
            }
        }
        
        self.tools["sec_filing_search"] = {
            "name": "sec_filing_search",
            "description": "Retrieve and search the latest SEC 10-K filing using Chroma RAG. Use item_1 for Business, item_1A for Risk Factors, item_7 for Management Discussion and Analysis, and the relevant financial statement section (often item_8 or item_15 depending on filing layout). Supply the optional section parameter to restrict retrieval to that section, or omit it for unrestricted search.",
            "function": search_sec_filings,
            "parameters": {
                "type": "object",
                "properties": {
                    "ticker": {"type": "string", "description": "SEC-listed company ticker"},
                    "query": {"type": "string", "description": "Narrative question to retrieve evidence for"},
                    "top_k": {
                        "type": "integer",
                        "description": "Number of relevant filing chunks (1-10)"
                    },
                    "section": {
                        "type": "string",
                        "description": "Optional SEC 10-K section filter, e.g. item_1, item_1A, item_7, item_1A, or item_15",
                        "enum": [
                            "item_1", "item_1A", "item_1B", "item_1C",
                            "item_2", "item_3", "item_4", "item_5", "item_6",
                            "item_7", "item_7A", "item_8", "item_9", "item_9A",
                            "item_9B", "item_9C", "item_10", "item_11", "item_12",
                            "item_13", "item_14", "item_15", "item_16"
                        ]
                    }
                },
                "required": ["ticker", "query"]
            }
        }

        self.tools["peer_comparison"] = {
            "name": "peer_comparison",
            "description": "Compare current market-ratio snapshots for explicitly supplied peer tickers. Never infer or invent peer companies; use only tickers provided by the user or supported by retrieved evidence.",
            "function": compare_peer_ratios,
            "parameters": {
                "type": "object",
                "properties": {
                    "tickers": {"type": "array", "items": {"type": "string"}, "description": "List of company ticker symbols to compare (1-8)."}
                },
                "required": ["tickers"]
            }
        }

        self.tools["fact_checker"] = {
            "name": "fact_checker",
            "description": "Cross-reference a claim against multiple sources to verify accuracy. Use this for critical numerical claims before including them in reports.",
            "function": fact_check,
            "parameters": {
                "type": "object",
                "properties": {
                    "claim": {"type": "string", "description": "The claim to verify"},
                    "sources": {"type": "array", "description": "List of source dictionaries with value and source_name"}
                },
                "required": ["claim", "sources"]
            }
        }
    
    def _calculator_router(self, calculation_type: str, inputs: Dict[str, Any]) -> Dict[str, Any]:
        """Route financial calculations, including year-wise margin calculations."""

        if "revenue" not in inputs and "total_revenue" in inputs:
            inputs["revenue"] = inputs["total_revenue"]
        if calculation_type == "growth_rate":
            return calculate_growth_rate(
                current=inputs.get("current", 0),
                previous=inputs.get("previous", 1)
            )

        elif calculation_type == "margins":
            # Standard single-period calculation
            if "revenue" in inputs:
                return calculate_margins(
                    revenue=inputs["revenue"],
                    gross_profit=inputs.get("gross_profit"),
                    operating_income=inputs.get("operating_income"),
                    net_income=inputs.get("net_income")
                )

            # Year-wise calculations, e.g. revenue_2026
            years = {
                key.rsplit("_", 1)[1]
                for key in inputs
                if key.startswith("revenue_")
            }

            results = {}

            for year in sorted(years):
                revenue = inputs.get(f"revenue_{year}")

                if not revenue:
                    continue

                results[year] = calculate_margins(
                    revenue=revenue,
                    gross_profit=inputs.get(f"gross_profit_{year}"),
                    operating_income=inputs.get(f"operating_income_{year}"),
                    net_income=inputs.get(f"net_income_{year}")
                )

            return {
                "margins_by_period": results,
                "status": "success" if results else "failed"
            }

        elif calculation_type == "roe":
            return calculate_roe(
                net_income=inputs.get("net_income", 0),
                shareholders_equity=inputs.get("shareholders_equity", 1)
            )

        return {
            "error": f"Unknown calculation type: {calculation_type}",
            "status": "failed"
        }
    
    def list_tools(self) -> list:
        """List all available tool names."""
        return list(self.tools.keys())
    
    def get_tool_descriptions(self) -> str:
        """Get formatted descriptions for the LLM system prompt."""
        descriptions = []
        for name, tool in self.tools.items():
            desc = f"Tool: {name}\nDescription: {tool['description']}\nParameters: {json.dumps(tool['parameters'])}\n"
            descriptions.append(desc)
        return "\n".join(descriptions)
    
    def execute_tool(self, name: str, **kwargs) -> Dict[str, Any]:
        """Execute a tool with given parameters."""
        tool = self.tools.get(name)
        if not tool:
            return {"error": f"Tool '{name}' not found", "status": "failed"}
        try:
            return tool["function"](**kwargs)
        except Exception as e:
            return {"error": f"Tool execution failed: {str(e)}", "status": "failed"}


if __name__ == "__main__":
    registry = ToolRegistry()
    print(f"Registered {len(registry.list_tools())} tools:")
    for t in registry.list_tools():
        print(f"  - {t}")
