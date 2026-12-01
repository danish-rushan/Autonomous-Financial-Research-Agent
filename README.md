# ARA — Autonomous Financial Research Agent

ARA is a Python-based financial research agent that accepts a company/ticker and research question, retrieves company and financial evidence, calculates financial metrics deterministically, searches the latest SEC 10-K narrative using local Chroma RAG, and generates a Markdown research report.

## Implemented stack

- **LLM:** Groq API (`openai/gpt-oss-120b`)
- **LLM orchestration:** LangChain `ChatGroq` synthesis chain
- **Workflow orchestration:** LangGraph application workflow (`agent/graph.py`)
- **RAG:** SEC 10-K filing text, sentence-transformer embeddings, Chroma persistent vector store
- **Financial evidence:** SEC EDGAR XBRL Company Facts, with the existing Yahoo Finance fallback
- **Research tools:** 10 registered tools, including company profile, statements, ratios, web search, news sentiment, fact checking, explicit-ticker peer comparison, SEC filing search, calculator and report generation
- **Frontend:** Streamlit

## Setup (macOS)

1. Create and activate a Python 3.11 virtual environment:

   ```bash
   python3.11 -m venv .venv
   source .venv/bin/activate
   ```

2. Install dependencies:

   ```bash
   python -m pip install -r requirements.txt
   ```

3. Create the local environment file:

   ```bash
   cp .env.example .env
   ```

4. Edit `.env` and set:
   - `GROQ_API_KEY` — your Groq API key
   - `SEC_USER_AGENT` — an identifying value with a contact email, e.g. `ARA/1.0 name@example.com`
   - `NEWS_API_KEY` — optional; required only for NewsAPI-backed news sentiment
   - `CHROMA_PERSIST_DIR=./chroma_db`

   Never commit `.env` or share API keys.

## Run the web application

From the project root with `.venv` activated:

```bash
streamlit run app.py
```

Streamlit will print a local URL (normally `http://localhost:8501`). Open it in your browser, enter a company research request, and run ARA. The generated Markdown report can be downloaded from the page.

## Run the command-line agent

```bash
python -m agent.core
```

## Run tests

```bash
python -m pytest -q
```

## Peer comparison

Peer comparisons require explicit ticker symbols supplied by the user or supported by collected evidence. ARA does not guess competitors. These are current market-ratio snapshots and may not share identical observation timestamps.

## RAG behavior

When a ticker can be identified, ARA attempts to locate the latest 10-K filing in SEC submissions, extract its text, split it into overlapping chunks, embed and persist those chunks in Chroma, and retrieve the most relevant chunks for the research request. The vector collection keeps the latest indexed filing per ticker to avoid silently mixing old filing chunks with the current filing. SEC filing access requires a valid identifying `SEC_USER_AGENT`.

## Important limitations

- SEC XBRL tags vary by issuer; unavailable or unmapped facts must be treated as missing rather than inferred.
- The RAG index currently targets the latest 10-K primary document. It does not yet parse every exhibit or all historical filings.
- NewsAPI is optional and depends on a valid API key and its account limits.
- A successful report is research assistance, not investment advice. Verify critical figures against the original filings before relying on them.
