# 🤖 Autonomous Financial Research Agent

An AI-powered autonomous agent that performs financial research by gathering data from multiple sources (SEC filings, financial APIs, news, web search) and synthesizing findings into structured investment research reports.

## 🎯 What It Does

- **Receives a research query** (e.g., "Analyze Microsoft stock")
- **Plans the research** using ReAct reasoning loop
- **Gathers data** from 10+ tools including:
  - Company profiles (yfinance)
  - Financial statements & ratios
  - Web search (DuckDuckGo)
  - News sentiment analysis
  - Fact checking across sources
- **Synthesizes findings** into professional markdown reports

## 🛠️ Tech Stack

| Component | Technology |
|-----------|-----------|
| LLM | Groq API (Llama 3.1 - Free tier) |
| Agent Framework | LangChain + LangGraph |
| Vector Database | Chroma (local) |
| Financial Data | yfinance |
| Web Search | DuckDuckGo |
| News | NewsAPI + VADER Sentiment |
| Language | Python 3.9+ |

## 🚀 Getting Started

### 1. Clone the repository
```bash
git clone https://github.com/danish-rushan/Autonomous-Financial-Research-Agent.git
cd Autonomous-Financial-Research-Agent
```

### 2. Install dependencies
```bash
pip3 install -r requirements.txt
```

### 3. Set up API keys
```bash
cp .env.example .env
# Edit .env with your API keys
```

### 4. Run the agent
```bash
python3 agent/core.py
```

## 📁 Project Structure

```
Autonomous-Financial-Research-Agent/
├── agent/              # Core agent logic (ReAct loop)
├── tools/              # 10+ research tools
├── memory/             # Vector DB & context management
├── synthesis/          # Multi-source synthesis engine
├── evaluation/         # Quality metrics & benchmarks
├── tests/              # Unit tests
└── docs/               # Documentation
```

## 👤 Author

**Danish Rushan** - [GitHub](https://github.com/danish-rushan)
