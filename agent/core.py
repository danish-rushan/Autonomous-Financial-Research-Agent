import re
import os
import json
from datetime import datetime, timezone

from dotenv import load_dotenv
from groq import Groq
from langchain_groq import ChatGroq
from langchain_core.prompts import ChatPromptTemplate
from langchain_core.output_parsers import StrOutputParser
from tools.tool_registry import ToolRegistry
from agent.metrics import calculate_financial_metrics


load_dotenv()
def compact_tool_output(data, max_chars=3500):
    """Send a concise, relevant tool summary to Groq without losing key metrics."""

    if not isinstance(data, dict):
        return json.dumps(data, default=str)

    compact = dict(data)

    statement_data = data.get("data")

    if isinstance(statement_data, dict):

        statement_type = str(data.get("statement_type", "")).lower()

        important_fields = {
            "income": [
                "Total Revenue",
                "Operating Revenue",
                "Cost Of Revenue",
                "Reconciled Cost Of Revenue",
                "Gross Profit",
                "Operating Expense",
                "Research And Development",
                "Selling General And Administration",
                "Operating Income",
                "Total Operating Income As Reported",
                "EBIT",
                "EBITDA",
                "Normalized EBITDA",
                "Net Income",
                "Net Income From Continuing Operation Net Minority Interest",
                "Total Expenses",
                "Diluted EPS",
                "Basic EPS"
            ],

            "balance": [
                "Cash Cash Equivalents And Short Term Investments",
                "Cash And Cash Equivalents",
                "Other Short Term Investments",
                "Receivables",
                "Accounts Receivable",
                "Inventory",
                "Current Assets",
                "Current Liabilities",
                "Total Current Assets",
                "Total Current Liabilities",
                "Total Assets",
                "Total Liabilities",
                "Total Liabilities Net Minority Interest",
                "Stockholders Equity",
                "Total Equity Gross Minority Interest",
                "Total Debt",
                "Long Term Debt",
                "Current Debt",
                "Working Capital"
            ],

            "cashflow": [
                "Operating Cash Flow",
                "Cash Flow From Continuing Operating Activities",
                "Free Cash Flow",
                "Capital Expenditure",
                "Capital Expenditures",
                "Investing Cash Flow",
                "Financing Cash Flow",
                "Cash Flow From Continuing Investing Activities",
                "Cash Flow From Continuing Financing Activities",
                "End Cash Position",
                "Beginning Cash Position",
                "Changes In Cash",
                "Depreciation And Amortization",
                "Stock Based Compensation",
                "Repurchase Of Capital Stock"
            ]
        }

        selected_fields = important_fields.get(statement_type, [])

        selected_data = {
            field: statement_data[field]
            for field in selected_fields
            if field in statement_data
        }

        # Keep a fallback if a provider uses different field names.
        if not selected_data:
            selected_data = dict(list(statement_data.items())[:20])

        compact["data"] = selected_data

    # Keep company descriptions useful but prevent long text from dominating.
    if isinstance(compact.get("description"), str):
        compact["description"] = compact["description"][:1000]

    serialized = json.dumps(compact, default=str)

    # Remove low-priority narrative fields if the summary is still large.
    if len(serialized) > max_chars:
        compact.pop("description", None)
        serialized = json.dumps(compact, default=str)

    # Enforce a real maximum size for every tool response.
    if len(serialized) > max_chars:
        serialized = (
            serialized[:max_chars]
            + "\n[Evidence truncated to fit the tool-output budget.]"
        )

    return serialized

def _trim_nested(value, text_limit=700, list_limit=4):
    """Limit nested evidence without producing malformed JSON."""

    if isinstance(value, dict):
        return {
            key: _trim_nested(item, text_limit, list_limit)
            for key, item in value.items()
        }

    if isinstance(value, list):
        return [
            _trim_nested(item, text_limit, list_limit)
            for item in value[:list_limit]
        ]

    if isinstance(value, str) and len(value) > text_limit:
        return value[:text_limit] + " [excerpt shortened]"

    return value


def compact_synthesis_result(tool_name, result, max_chars):
    """Build structured, bounded evidence for the final analysis."""

    if not isinstance(result, dict):
        return _trim_nested(result, text_limit=500, list_limit=3)

    # SEC evidence: preserve section metadata and actual retrieved matches.
    if "sec_filing" in tool_name:
        matches = result.get("matches", [])

        for match_count, text_limit in [
            (4, 850),
            (3, 700),
            (2, 550),
            (2, 400),
            (1, 300)
        ]:
            candidate = _trim_nested(
                result,
                text_limit=text_limit,
                list_limit=4
            )

            if isinstance(matches, list):
                candidate["matches"] = [
                    _trim_nested(match, text_limit, 4)
                    for match in matches[:match_count]
                ]

            if len(json.dumps(candidate, default=str)) <= max_chars:
                return candidate

    # Financial statement evidence: retain important statement fields.
    elif "financial_data" in tool_name:
        candidate = dict(result)
        statement_data = result.get("data")
        statement_type = str(
            result.get("statement_type", "")
        ).lower()

        important_fields = {
            "income": [
                "Total Revenue", "Operating Revenue",
                "Cost Of Revenue", "Gross Profit",
                "Operating Expense", "Research And Development",
                "Selling General And Administration",
                "Operating Income", "EBIT", "Net Income",
                "Diluted EPS", "Basic EPS"
            ],
            "balance": [
                "Cash Cash Equivalents And Short Term Investments",
                "Cash And Cash Equivalents", "Receivables",
                "Accounts Receivable", "Inventory",
                "Current Assets", "Current Liabilities",
                "Total Current Assets", "Total Current Liabilities",
                "Total Assets", "Total Liabilities",
                "Stockholders Equity", "Total Debt",
                "Long Term Debt", "Current Debt"
            ],
            "cashflow": [
                "Operating Cash Flow", "Free Cash Flow",
                "Capital Expenditure", "Capital Expenditures",
                "Investing Cash Flow", "Financing Cash Flow",
                "Depreciation And Amortization",
                "Stock Based Compensation",
                "Repurchase Of Capital Stock"
            ]
        }

        if isinstance(statement_data, dict):
            fields = important_fields.get(statement_type, [])

            selected = {
                field: statement_data[field]
                for field in fields
                if field in statement_data
            }

            if selected:
                candidate["data"] = selected

        for text_limit in (500, 350, 200):
            trimmed = _trim_nested(candidate, text_limit, 4)

            if len(json.dumps(trimmed, default=str)) <= max_chars:
                return trimmed

    # Calculated metrics and other research results.
    for text_limit in (700, 500, 300, 150):
        candidate = _trim_nested(result, text_limit, 4)

        if len(json.dumps(candidate, default=str)) <= max_chars:
            return candidate

    return _trim_nested(result, text_limit=100, list_limit=2)


class FinancialResearchAgent:

    def __init__(self):
        api_key = os.getenv("GROQ_API_KEY")

        if not api_key:
            raise ValueError("GROQ_API_KEY is missing from .env")

        self.client = Groq(api_key=api_key)
        self.model = "openai/gpt-oss-120b"

        # LangChain uses the same Groq provider, API key, and model for synthesis.
        # The direct Groq client above remains responsible for the existing tool loop.
        self.langchain_llm = ChatGroq(
            model=self.model,
            api_key=api_key,
            temperature=0,
            max_tokens=4000
        )

        self.analysis_prompt = ChatPromptTemplate.from_messages([
            (
                "system",
                "You are an autonomous financial research analyst. "
                "Analyze only the evidence supplied by the research agent. "
                "Never invent financial figures, dates, sources, or company information. "
                "Distinguish sourced facts, calculated values, and interpretations. "
                "Disclose missing or conflicting evidence."
            ),
            (
                "human",
                "Original research request:\n{prompt}\n\n"
                "Collected research evidence (JSON):\n{evidence}\n\n"
                "Analysis requirements:\n{instructions}"
            )
        ])

        self.analysis_chain = (
            self.analysis_prompt
            | self.langchain_llm
            | StrOutputParser()
        )

        self.tool_registry = ToolRegistry()

        print("Registered Research tools:", self.tool_registry.list_tools())
        print("Financial Research Agent initialized successfully!")

    def _build_sources(self, research_data):
        """Extract source information from collected tool results."""

        sources = []
        seen = set()

        for tool_name, result in research_data.items():
            if not isinstance(result, dict):
                continue

            source_name = (
                result.get("source")
                or result.get("source_name")
                or tool_name
            )

            filing = result.get("filing") if isinstance(result.get("filing"), dict) else {}
            source_url = (
                result.get("source_url")
                or result.get("url")
                or filing.get("document_url")
            )

            retrieved_at = (
                result.get("retrieved_at")
                or result.get("timestamp")
            )

            reporting_period = (
                result.get("period")
                or result.get("reporting_period")
                or filing.get("report_date")
                or filing.get("filing_date")
            )

            if source_url or result.get("source"):
                key = (source_name, source_url)

                if key not in seen:
                    sources.append({
                        "source_name": source_name,
                        "url": source_url,
                        "retrieved_at": retrieved_at,
                        "reporting_period": reporting_period
                    })
                    seen.add(key)

        if not sources:
            sources.append({
                "source_name": "Research tool outputs",
                "retrieved_at": datetime.now(timezone.utc).isoformat()
            })

        return sources

    def generate_response(self, prompt):
        """Research a company and automatically generate a final report."""

        try:
            groq_tools = []

            for tool in self.tool_registry.tools.values():
                 # Report generation is handled automatically after research.
                if tool["name"] in ("report_generator", "calculator"):
                    continue
                groq_tools.append({
                    "type": "function",
                    "function": {
                        "name": tool["name"],
                        "description": tool["description"],
                        "parameters": tool["parameters"]
                    }
                })

            messages = [
                {
                    "role": "system",
                    "content": (
                        "You are an autonomous financial research analyst. "
                        "Use research tools to collect relevant evidence. "

                        "Never invent financial figures, dates, sources, "
                        "or company information. "

                        "Check reporting periods, currencies, and units. "
                        "Distinguish retrieved facts from interpretations. "
                        "Disclose missing or conflicting evidence. "

                        "Avoid repeating identical tool calls. "
                        "Use the fact_checker for important numerical claims "
                        "when sufficient source values are available. "

                        "Collect company profile, financial data, key ratios, "
                        "and relevant recent news when appropriate. "
                        "Use sec_filing_search to retrieve supporting narrative evidence "
                        "from the latest SEC 10-K. Select the appropriate section filter: "
                        "item_1 for business operations and business model; "
                        "item_1A for risk factors; "
                        "item_7 for management discussion, financial trends, liquidity, "
                        "and cash flows; "
                        "item_15 for financial statements when the filing places them there. "
                        "If the relevant section is uncertain, omit the section filter "
                        "rather than guessing. "
                    )
                },
                {
                    "role": "user",
                    "content": prompt
                }
            ]

            executed_calls = set()
            research_data = {}

            # Research execution loop
            for iteration in range(5):

                
                try:
                    response = self.client.chat.completions.create(
                        model=self.model,
                        messages=messages,
                        tools=groq_tools,
                        tool_choice="auto",
                        temperature=0.2,
                        max_completion_tokens=1000,
                        reasoning_effort="low"
                    )
                except Exception as error:
                    if "output_parse_failed" in str(error):
                        print("\nTool-call parsing failed. Switching to report generation.")
                        break
                    raise


                assistant_message = response.choices[0].message

                if not assistant_message.tool_calls:
                    break

                messages.append(
                    assistant_message.model_dump(exclude_none=True)
                )

                for tool_call in assistant_message.tool_calls:

                    tool_name = tool_call.function.name

                    try:
                        tool_arguments = json.loads(
                            tool_call.function.arguments or "{}"
                        )
                    except json.JSONDecodeError:
                        tool_arguments = {}

                    call_key = (
                        tool_name,
                        json.dumps(tool_arguments, sort_keys=True)
                    )

                    if call_key in executed_calls:
                        tool_result = {
                            "status": "skipped",
                            "message": "Duplicate tool call."
                        }

                    else:
                        executed_calls.add(call_key)

                        print(f"\nExecuting research tool: {tool_name}")
                        print("Arguments:", tool_arguments)

                        tool_result = self.tool_registry.execute_tool(
                            tool_name,
                            **tool_arguments
                        )
                        print(
                            f"DEBUG | {tool_name} | "
                            f"type={type(tool_result).__name__} | "
                            f"status={tool_result.get('status') if isinstance(tool_result, dict) else 'NOT A DICT'} | "
                            f"error={tool_result.get('error') if isinstance(tool_result, dict) else tool_result}"
                        )

                        # Preserve successful research evidence.
                        if (
                            tool_name != "report_generator"
                            and isinstance(tool_result, dict)
                            and tool_result.get("status") != "failed"
                        ):
                            research_key = f"{tool_name}_{len(research_data)+1}"
                            research_data[research_key] = tool_result

                    messages.append({
                        "role": "tool",
                        "tool_call_id": tool_call.id,
                        "content": compact_tool_output(tool_result)
                    })

           
            # Ensure all essential annual financial statements are collected.
            ticker = None

            for result in research_data.values():
                if isinstance(result, dict) and result.get("ticker"):
                    ticker = str(result["ticker"]).upper()
                    break

            # Extract a ticker from the user's query if the profile tool did not return one.
            if not ticker:
                match = re.search(
                    r"\b(?:ticker|symbol)\s*[:=]?\s*([A-Z][A-Z0-9.-]{0,9})\b",
                    prompt,
                    re.IGNORECASE
                )

                if not match:
                    match = re.search(
                        r"\(([A-Z][A-Z0-9.-]{0,9})\)",
                        prompt.upper()
                    )

                if match:
                    ticker = match.group(1).upper()

            supplemental_results = []

            # Ensure that the three essential SEC narrative sections are retrieved.
            required_sec_sections = {
                "item_1": (
                    "NVIDIA business model, GPU products, accelerated computing, "
                    "AI platforms, data center, gaming, automotive, networking, "
                    "software, licensing and customer markets"
                ),
                "item_1A": (
                    "Principal risks including competition, customer concentration, "
                    "third-party suppliers, manufacturing capacity, product defects, "
                    "export controls, cybersecurity and international operations"
                ),
                "item_7": (
                    "Management discussion and analysis: Compute and Networking "
                    "segment revenue and operating income, Graphics segment revenue "
                    "and operating income, Data Center growth, Gaming, Automotive, "
                    "R&D, SG&A, gross margin, liquidity, cash flows and capital expenditures"
                )
            }


            def has_sec_section(section):
                target = section.lower()

                for existing in research_data.values():
                    if not isinstance(existing, dict):
                        continue

                    if existing.get("status") != "success":
                        continue

                    filtered_section = str(
                        existing.get("section_filter", "")
                    ).strip().lower()

                    if filtered_section == target:
                        return True

                    for match in existing.get("matches", []):
                        if not isinstance(match, dict):
                            continue

                        metadata = match.get("metadata", {})
                        if not isinstance(metadata, dict):
                            metadata = {}

                        found_section = str(
                            match.get("section")
                            or metadata.get("section")
                            or ""
                        ).strip().lower()

                        if found_section == target:
                            return True

                return False


            if ticker:
                for section, query in required_sec_sections.items():

                    if has_sec_section(section):
                        print(f"\nSEC section already retrieved: {section}")
                        continue

                    print(f"\nRetrieving SEC filing section: {section}")

                    rag_result = self.tool_registry.execute_tool(
                        "sec_filing_search",
                        ticker=ticker,
                        query=query,
                        top_k=8,
                        section=section
                    )

                    if (
                        isinstance(rag_result, dict)
                        and rag_result.get("status") == "success"
                        and rag_result.get("matches")
                    ):
                        research_key = (
                            f"sec_filing_{section}_{len(research_data) + 1}"
                        )

                        research_data[research_key] = rag_result

                        print(
                            f"SEC section retrieved successfully: {section} "
                            f"({len(rag_result['matches'])} matches)"
                        )

                    else:
                        print(
                            f"WARNING: SEC section {section} could not be retrieved: "
                            f"{rag_result.get('error', 'No matching evidence') if isinstance(rag_result, dict) else rag_result}"
                        )

            if ticker:
                for statement_type in ("income", "balance", "cashflow"):

                    already_collected = any(
                        isinstance(result, dict)
                        and result.get("statement_type") == statement_type
                        and result.get("status") in ("success", "partial")
                        for result in research_data.values()
                    )

                    if already_collected:
                        continue

                    print(
                        f"\nRetrieving required financial statement: "
                        f"{statement_type}"
                    )

                    result = self.tool_registry.execute_tool(
                        "financial_data",
                        ticker=ticker,
                        statement_type=statement_type,
                        period="annual"
                    )

                    if (
                        isinstance(result, dict)
                        and result.get("status") in ("success", "partial")
                    ):
                        research_key = f"financial_data_{len(research_data) + 1}"
                        research_data[research_key] = result
                        supplemental_results.append(result)

                    else:
                        print(
                            f"WARNING: {statement_type} unavailable: "
                            f"{result.get('error', 'Unknown error')}"
                        )

            # Send any newly retrieved statements to Groq.
            for result in supplemental_results:
                messages.append({
                    "role": "user",
                    "content": (
                        "Additional financial statement retrieved. "
                        "Use this evidence in your analysis:\n"
                        + compact_tool_output(result)
                    )
                })

            if not research_data:
                return (
                    "Research could not be completed because no usable "
                    "tool evidence was collected."
                )

            # Calculate financial metrics in Python.
            calculated_metrics = calculate_financial_metrics(research_data)

            research_data["calculated_financial_metrics"] = calculated_metrics

            messages.append({
                "role": "user",
                "content": (
                    "IMPORTANT: The following financial metrics were calculated "
                    "deterministically using the retrieved financial statements. "
                    "Use these values as the authoritative calculated results. "
                    "Do not replace them with guesses or independently calculated "
                    "contradictory figures:\n"
                    + json.dumps(calculated_metrics, default=str)
                )
            })


            # Synthesize the collected evidence through the LangChain ChatGroq chain.
            analysis_instructions = (
                "Stop using tools. Produce a concise, professional financial research report "
                "using only the supplied evidence. "

                "Use all relevant SEC filing matches, not just their metadata. "
                "A non-empty matches array means evidence was retrieved. "
                "Use Item 1 for business operations, Item 1A for risk factors, "
                "Item 7 for management discussion and financial trends, and "
                "Item 15 for financial statements when applicable. "
                "Identify the SEC result and filing section supporting each discussion. "

                "Do not claim that company information, risks, MD&A, segment data, "
                "financial statement fields or cash-flow figures are missing when they "
                "are present in the supplied evidence. "

                "Use the Python-calculated financial metrics as authoritative. "
                "Use reported Gross Profit when available. "
                "Distinguish reported values, calculated metrics and interpretations. "
                "Use the correct currency, units and fiscal reporting periods. "

                "Discuss revenue, cost of revenue, gross profit, operating expenses, "
                "operating income and net income where available. "
                "Discuss annual profitability using the calculated annual margins. "
                "Discuss liquidity and leverage using the explicitly labelled "
                "calculated balance-sheet metrics. "
                "Do not confuse current snapshot ratios with annual historical ratios. "

                "Include retrieved operating, investing and financing cash flows. "
                "Do not infer the individual activities behind aggregate cash flows. "
                "Do not call the cash-and-receivables ratio a standardized quick ratio. "
                "Do not label long-term-debt-to-equity as total debt-to-equity. "

                "Do not invent company descriptions, news, valuation figures, "
                "segment explanations, forecasts or investment recommendations. "
                "Do not describe valuation as cheap or expensive without comparative evidence. "

                "Include these sections: company overview, financial performance, "
                "profitability, liquidity, leverage, cash flows, valuation, risks, "
                "information gaps and outlook. "
                "For each section, explain what the retrieved evidence supports. "
                "State genuine information gaps accurately."
                "Do not infer pricing power, operational efficiency or competitive "
                "advantages from margins alone. Do not use generic liquidity thresholds "
                "as proof of financial strength. Do not attribute aggregate investing "
                "or financing cash flows to capital expenditure, acquisitions, debt "
                "repayment or share repurchases without retrieved line-item evidence. "
                "Never describe valuation multiples as modest, cheap or expensive "
                "without supporting comparative evidence. Omit unsupported interpretations. "
                "Use non-null key_ratios values when preparing valuation. "
                "Do not claim valuation data is unavailable when market multiples "
                "or market capitalization are present in the evidence. "
                "Distinguish current market snapshots from annual financial figures. "
                "Review multiple SEC matches together rather than relying on one excerpt. "
                "Summarize the principal risks supported by the retrieved Risk Factors "
                "matches. Use retrieved segment revenue and operating income figures "
                "when available in MD&A. "
                "All annual profitability margins in calculated_financial_metrics "
                "are calculated values, not directly reported margin fields. "
                "Do not infer the composition of aggregate investing or financing "
                "cash flows without supporting line items. "
                "Never confuse segment revenue with segment operating income. "
                "Only report segment figures when the supplied excerpt clearly "
                "identifies the corresponding metric and fiscal period. "
                "Summarize all material risks explicitly supported by the retrieved "
                "Risk Factors excerpts. "
                "Do not infer pricing power, cost efficiency or cash-based earnings "
                "from financial ratios or margins alone. "
                "Do not infer the composition of aggregate investing or financing "
                "cash flows. "
                "Complete every required report section, including Outlook. "
                "Keep the report concise and avoid repeating the same evidence. "
                "Before comparing operating cash flow with net income, compare "
                "the actual reported values for each fiscal year. Never claim "
                "operating cash flow exceeds net income unless the figures "
                "support that statement. Do not invent explanations for differences. "
            )

            # Build structured evidence for synthesis.
            # Full research_data is retained separately during report generation.
            evidence_items = []
            remaining_chars = 15000

            metric_fields = {
                "revenue_usd",
                "gross_profit_usd",
                "operating_income_usd",
                "net_income_usd",
                "gross_margin_pct",
                "operating_margin_pct",
                "net_margin_pct",
                "revenue_growth_yoy_pct",
                "net_income_growth_yoy_pct",
                "current_ratio",
                "cash_receivables_ratio",
                "long_term_debt_to_equity_pct",
                "operating_cash_flow_usd",
                "operating_cash_flow_margin_pct",
                "investing_cash_flow_usd",
                "financing_cash_flow_usd",
                "capital_expenditure_usd"
            }

            ratio_fields = [
                "pe_ratio", "forward_pe", "peg_ratio",
                "price_to_book", "price_to_sales",
                "enterprise_value", "market_cap",
                "profit_margins", "revenue_growth",
                "earnings_growth", "return_on_equity",
                "return_on_assets", "debt_to_equity",
                "current_ratio", "quick_ratio",
                "ticker", "company_name", "currency",
                "source", "source_url", "retrieved_at",
                "metric_units", "status"
            ]

            profile_fields = [
                "ticker", "name", "industry", "sector",
                "state_of_incorporation", "business_address",
                "description", "source", "source_url",
                "retrieved_at", "status"
            ]


            def evidence_priority(item):
                name = item[0].lower()

                if name == "calculated_financial_metrics":
                    return 0
                if "key_ratios" in name:
                    return 1
                if "company_profile" in name:
                    return 2
                if "sec_filing" in name and "item_7" in name:
                    return 3
                if "sec_filing" in name and "item_1a" in name:
                    return 4
                if "sec_filing" in name and "item_1" in name:
                    return 5
                if "financial_data" in name:
                    return 6

                return 7


            ordered_items = sorted(
                research_data.items(),
                key=evidence_priority
            )

            for tool_name, result in ordered_items:

                name = tool_name.lower()

                if tool_name == "calculated_financial_metrics":

                    payload = {
                        "currency": result.get("currency"),
                        "definitions": result.get("definitions"),
                        "periods": {
                            period: {
                                key: value
                                for key, value in values.items()
                                if key in metric_fields
                            }
                            for period, values in result.get("periods", {}).items()
                        }
                    }
                    item_limit = 2500

                elif "key_ratios" in name:

                    payload = {
                        key: result[key]
                        for key in ratio_fields
                        if key in result
                    }
                    item_limit = 1500

                elif "company_profile" in name:

                    payload = {
                        key: result[key]
                        for key in profile_fields
                        if key in result
                    }
                    item_limit = 700

                elif "sec_filing" in name:

                    item_limit = (
                        3000 if "item_7" in name
                        else 2500 if "item_1a" in name
                        else 2200
                    )

                    payload = compact_synthesis_result(
                        tool_name,
                        result,
                        max_chars=item_limit
                    )

                elif "financial_data" in name:

                    item_limit = 1000

                    payload = compact_synthesis_result(
                        tool_name,
                        result,
                        max_chars=item_limit
                    )

                else:

                    item_limit = 500

                    payload = compact_synthesis_result(
                        tool_name,
                        result,
                        max_chars=item_limit
                    )

                evidence_item = {
                    "tool": tool_name,
                    "result": payload
                }

                encoded_size = len(json.dumps(evidence_item, default=str))

                if encoded_size > remaining_chars:
                    print(f"Evidence omitted due to budget: {tool_name}")
                    continue

                evidence_items.append(evidence_item)
                remaining_chars -= encoded_size


            evidence_json = json.dumps(evidence_items, default=str)

            print(
                f"Synthesis evidence: {len(evidence_items)} results, "
                f"{len(evidence_json)} characters"
            )

            analysis = self.analysis_chain.invoke({
                "prompt": prompt,
                "evidence": evidence_json,
                "instructions": analysis_instructions
            })

            if not analysis or not analysis.strip():
                analysis = "The research was collected, but analysis was unavailable."

            # Prepare report sections from actual tool outputs.
            sections = {
                "Research Analysis": analysis
            }
            sources = self._build_sources(research_data)

            # Automatically generate the final report.
            report_result = self.tool_registry.execute_tool(
                "report_generator",
                template="full_report",
                sections=sections,
                sources=sources
            )

            if (
                not isinstance(report_result, dict)
                or report_result.get("status") != "success"
            ):
                return (
                    "Research analysis completed, but report generation "
                    f"failed: {report_result}"
                )

            print("\nFinal report generated successfully.")

            return report_result["report"]

        except Exception as error:
            return f"Agent Error: {str(error)}"


if __name__ == "__main__":

    agent = FinancialResearchAgent()

    result = agent.generate_response(
        "Research NVIDIA (NVDA). Retrieve its company profile, "
        "financial data and key financial ratios. Explain its "
        "financial position using the retrieved evidence."
    )

    print("\nAgent Report:\n")
    print(result)
