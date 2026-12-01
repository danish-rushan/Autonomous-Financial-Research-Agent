"""Section-aware local Chroma RAG for SEC 10-K filings."""

from __future__ import annotations

import os
import re
from functools import lru_cache
from datetime import datetime, timezone
from urllib.request import Request, urlopen

import chromadb
from chromadb.utils.embedding_functions import SentenceTransformerEmbeddingFunction
from bs4 import BeautifulSoup
from langchain_text_splitters import RecursiveCharacterTextSplitter

from tools.sec_edgar import get_latest_10k_document


SECTION_TITLES = {
    "1": "Business",
    "1A": "Risk Factors",
    "1B": "Unresolved Staff Comments",
    "1C": "Cybersecurity",
    "2": "Properties",
    "3": "Legal Proceedings",
    "4": "Mine Safety Disclosures",
    "5": "Market for Registrant's Common Equity",
    "6": "Selected Financial Data",
    "7": "Management Discussion and Analysis",
    "7A": "Market Risk Disclosures",
    "8": "Financial Statements",
    "9": "Accountant Changes and Disagreements",
    "9A": "Controls and Procedures",
    "9B": "Other Information",
    "9C": "Disclosure Regarding Foreign Jurisdictions",
    "10": "Directors and Corporate Governance",
    "11": "Executive Compensation",
    "12": "Security Ownership",
    "13": "Related Party Transactions",
    "14": "Principal Accountant Fees",
    "15": "Exhibits and Financial Statement Schedules",
    "16": "Form 10-K Summary",
}

ITEM_PATTERN = re.compile(
    r"^\s*ITEM\s+(1A|1B|1C|7A|9A|9B|9C|10|11|12|13|14|15|16|1|2|3|4|5|6|7|8)\.?\s*(.*)$",
    re.IGNORECASE,
)


@lru_cache(maxsize=1)
def _collection():
    path = os.getenv("CHROMA_PERSIST_DIR", "./chroma_db")
    client = chromadb.PersistentClient(path=path)
    embedding_function = SentenceTransformerEmbeddingFunction(
        model_name="all-MiniLM-L6-v2"
    )
    return client.get_or_create_collection(
        name="ara_sec_filings",
        metadata={"hnsw:space": "cosine"},
        embedding_function=embedding_function,
    )


def _fetch_filing(url: str) -> str:
    agent = os.getenv("SEC_USER_AGENT", "").strip()
    if not agent or "@" not in agent:
        raise RuntimeError(
            "Set SEC_USER_AGENT in .env to an identifying value with a contact email."
        )

    req = Request(
        url,
        headers={"User-Agent": agent, "Accept-Encoding": "identity"},
    )

    with urlopen(req, timeout=45) as response:
        raw = response.read()
        charset = response.headers.get_content_charset() or "utf-8"

    soup = BeautifulSoup(
        raw.decode(charset, errors="replace"),
        "html.parser",
    )

    for node in soup(["script", "style", "ix:header", "ix:hidden"]):
        node.decompose()

    # Preserve HTML block boundaries so SEC Item headings remain detectable.
    raw_lines = soup.get_text("\n", strip=True).splitlines()
    lines = [
        re.sub(r"\s+", " ", line).strip()
        for line in raw_lines
        if line.strip()
    ]

    return "\n".join(lines)


def _extract_sections(text: str) -> list[tuple[str, str, str]]:
    """Extract actual 10-K sections while ignoring the table of contents."""

    lines = text.splitlines()
    business_start = None

    for index, line in enumerate(lines):
        if re.match(
            r"^\s*ITEM\s+1\.?\s+BUSINESS\b",
            line,
            re.IGNORECASE,
        ):
            business_start = index
            break

    if business_start is None:
        return [("unclassified", "Unclassified filing text", text)]

    headings = []
    seen_items = set()

    for index in range(business_start, len(lines)):
        line = lines[index]

        if len(line) > 180:
            continue

        match = ITEM_PATTERN.match(line)
        if not match:
            continue

        item = match.group(1).upper()

        if item in seen_items:
            continue

        seen_items.add(item)
        heading_title = match.group(2).strip(" .:-–—")
        headings.append((index, item, heading_title))

    sections = []

    for position, (section_start, item, heading_title) in enumerate(headings):
        section_end = (
            headings[position + 1][0]
            if position + 1 < len(headings)
            else len(lines)
        )

        section_text = "\n".join(
            lines[section_start + 1:section_end]
        ).strip()

        if not section_text:
            continue

        base_title = SECTION_TITLES[item]

        if heading_title and heading_title.casefold() != base_title.casefold():
            title = f"{base_title} — {heading_title}"
        else:
            title = base_title

        sections.append((f"item_{item}", title, section_text))

    return sections or [
        ("unclassified", "Unclassified filing text", text)
    ]


def search_sec_filings(
    ticker: str,
    query: str,
    top_k: int = 5,
    section: str = None,
) -> dict:
    """Index the latest 10-K by section and return relevant evidence chunks."""

    ticker = str(ticker or "").strip().upper()
    query = str(query or "").strip()
    section = str(section or "").strip().lower()

    valid_sections = {
        "item_1", "item_1a", "item_1b", "item_1c",
        "item_2", "item_3", "item_4", "item_5", "item_6",
        "item_7", "item_7a", "item_8", "item_9", "item_9a",
        "item_9b", "item_9c", "item_10", "item_11", "item_12",
        "item_13", "item_14", "item_15", "item_16",
    }

    if section and section not in valid_sections:
        return {
            "status": "failed",
            "error": f"Invalid SEC section: {section}",
            "valid_sections": sorted(valid_sections),
        }
    if section:
        section = re.sub(
            r"^(item_\d+)([a-z])$",
            lambda match: match.group(1) + match.group(2).upper(),
            section,
        )

    if not ticker or not query:
        return {
            "status": "failed",
            "error": "Both ticker and query are required.",
        }

    try:
        filing = get_latest_10k_document(ticker)

        if filing.get("status") != "success":
            return filing

        text = _fetch_filing(filing["document_url"])

        if len(text) < 1000:
            return {
                "status": "failed",
                "ticker": ticker,
                "error": "SEC filing text extraction returned too little content.",
                "filing": filing,
            }

        sections = _extract_sections(text)

        splitter = RecursiveCharacterTextSplitter(
            chunk_size=1200,
            chunk_overlap=180,
        )

        chunks = []
        chunk_sections = []

        for section_id, section_title, section_text in sections:
            section_chunks = splitter.split_text(
                f"SEC 10-K Section: {section_title}\n{section_text}"
            )

            for chunk in section_chunks:
                chunks.append(chunk)
                chunk_sections.append((section_id, section_title))

        collection = _collection()

        accession = filing["accession_number"]

        # Reuse the index if this exact filing and chunk count already exist.
        existing = collection.get(
            where={"ticker": ticker},
            include=["metadatas"],
        )

        existing_metadata = existing.get("metadatas") or []

        already_indexed = (
            len(existing_metadata) == len(chunks)
            and len(existing_metadata) > 0
            and all(
                metadata.get("accession_number") == accession
                for metadata in existing_metadata
            )
        )

        if not already_indexed:
            # Remove stale filing chunks only when a rebuild is necessary.
            collection.delete(where={"ticker": ticker})

            ids = [
                f"{accession}_{i}"
                for i in range(len(chunks))
            ]

            metadatas = [
                {
                    "ticker": ticker,
                    "form": filing["form"],
                    "filing_date": filing["filing_date"],
                    "report_date": filing.get("report_date") or "",
                    "source_url": filing["document_url"],
                    "accession_number": accession,
                    "chunk_index": i,
                    "section": chunk_sections[i][0],
                    "section_title": chunk_sections[i][1],
                }
                for i in range(len(chunks))
            ]

            collection.upsert(
                ids=ids,
                documents=chunks,
                metadatas=metadatas,
            )

        query_filter = {"ticker": ticker}

        if section:
            query_filter = {
                "$and": [
                    {"ticker": ticker},
                    {"section": section},
                ]
            }

        result = collection.query(
            query_texts=[query],
            n_results=min(max(int(top_k), 1), 10),
            where=query_filter,
        )

        docs = (result.get("documents") or [[]])[0]
        metas = (result.get("metadatas") or [[]])[0]
        distances = (result.get("distances") or [[]])[0]

        matches = []

        for doc, meta, distance in zip(docs, metas, distances):
            matches.append({
                "text": doc,
                "metadata": meta,
                "distance": distance,
            })

        return {
            "status": "success",
            "ticker": ticker,
            "query": query,
            "section_filter": section or None,
            "filing": filing,
            "indexed_chunks": len(chunks),
            "reindexed": not already_indexed,
            "sections_detected": [
                {"section": section_id, "title": section_title}
                for section_id, section_title, _ in sections
            ],
            "matches": matches,
            "source": "SEC EDGAR 10-K via section-aware Chroma RAG",
            "retrieved_at": datetime.now(timezone.utc).isoformat(),
        }

    except Exception as exc:
        return {
            "status": "failed",
            "ticker": ticker,
            "error": str(exc),
        }
