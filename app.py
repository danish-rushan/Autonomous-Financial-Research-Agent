"""Streamlit web interface for ARA."""
from pathlib import Path
import streamlit as st
from dotenv import load_dotenv

load_dotenv(Path(__file__).resolve().parent / ".env")

st.set_page_config(page_title="ARA | Financial Research Agent", page_icon="📊", layout="wide")
st.title("📊 ARA — Autonomous Financial Research Agent")
st.caption("AI-assisted company research using SEC filings, financial statements, deterministic calculations and source-grounded synthesis.")

with st.sidebar:
    st.subheader("Research workflow")
    st.markdown("1. Submit a company and research question\n2. ARA gathers financial and filing evidence\n3. ARA calculates and synthesizes findings\n4. Review and download the report")
    st.caption("Reports are for research and informational purposes, not personalized financial advice.")

query = st.text_area(
    "Research request",
    value="Research NVIDIA (NVDA). Retrieve its company profile, latest three completed annual financial statements, key financial ratios and latest available market valuation multiples. Analyze profitability, liquidity, leverage, cash flows, business operations and principal risks disclosed in its latest 10-K. Retrieve relevant SEC Item 1, Item 1A and Item 7 evidence. Clearly distinguish segment revenue from segment operating income. Do not invent or infer missing figures. Identify information gaps and cite the evidence used.",
    height=140,
    help="Include a company ticker in parentheses, for example Microsoft (MSFT).",
)

if st.button("Run financial research", type="primary", disabled=not query.strip()):
    if not st.session_state.get("ara_running", False):
        st.session_state.ara_running = True
        try:
            with st.spinner("ARA is researching the company. This may take a few minutes..."):
                from agent.graph import run_ara
                result = run_ara(query)
            if result.get("status") == "completed":
                st.session_state.ara_last_report = result.get("report", "")
                st.success("Research report generated.")
            else:
                st.error(result.get("error", "Research failed without a detailed error."))
        except Exception as exc:
            st.error(f"ARA could not start: {exc}")
        finally:
            st.session_state.ara_running = False

report = st.session_state.get("ara_last_report")
if report:
    st.divider()
    st.subheader("Research report")
    st.markdown(report)
    st.download_button(
        "Download report as Markdown",
        data=report,
        file_name="ARA_financial_research_report.md",
        mime="text/markdown",
    )
