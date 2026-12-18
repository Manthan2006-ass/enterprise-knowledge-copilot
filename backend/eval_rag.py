"""
RAG Retrieval & Latency Evaluation Script
---------------------------------------
Runs a 20-question benchmark (15 single-turn + 5 multi-turn follow-up queries)
against the live MongoDB Atlas Vector Search index and configured LLM provider
(Groq or Ollama), measuring:
  - Retrieval Hit Rate @5 (expected lecture / keyword match in top-5 chunks)
  - Citation Compliance Rate (inline [Lecture XX at MM:SS] or [Source: ...] present)
  - Embedding + Vector Search latency (ms)
  - Time-to-First-Token (TTFT) & Total Response latency (ms)

Usage:
    cd backend
    python eval_rag.py
"""
import asyncio
import json
import os
import re
import statistics
import sys
import time
from dotenv import load_dotenv

load_dotenv()

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")

from database import db
from embedding_utils import embed_query
from chat import needs_condensation, condense_query
from llm_provider import chat_completion_stream


# 20 realistic test cases against the CampusX LangChain / GenAI lecture corpus:
# - expected_lectures: acceptable lecture numbers that cover the topic
# - expected_keywords: fallback substring check if lecture metadata differs
TEST_CASES = [
    # --- 15 Single-Turn Technical Questions ---
    {
        "id": "Q01",
        "question": "What are the core components of LangChain?",
        "expected_lectures": ["3", "4", "03", "04"],
        "expected_keywords": ["component", "model", "prompt", "chain"],
        "history": [],
    },
    {
        "id": "Q02",
        "question": "What is the difference between LLMs and Chat Models in LangChain?",
        "expected_lectures": ["4", "5", "04", "05"],
        "expected_keywords": ["chat model", "llm", "message"],
        "history": [],
    },
    {
        "id": "Q03",
        "question": "How do PromptTemplates work in LangChain?",
        "expected_lectures": ["6", "06"],
        "expected_keywords": ["prompt", "template"],
        "history": [],
    },
    {
        "id": "Q04",
        "question": "How do you get structured output from an LLM in LangChain?",
        "expected_lectures": ["7", "07"],
        "expected_keywords": ["structured", "pydantic", "typeddict", "json"],
        "history": [],
    },
    {
        "id": "Q05",
        "question": "What are Output Parsers used for in LangChain?",
        "expected_lectures": ["8", "08"],
        "expected_keywords": ["parser", "output", "string", "json"],
        "history": [],
    },
    {
        "id": "Q06",
        "question": "How do sequential and parallel chains work in LangChain?",
        "expected_lectures": ["9", "09"],
        "expected_keywords": ["chain", "sequential", "parallel"],
        "history": [],
    },
    {
        "id": "Q07",
        "question": "What are Runnables in LangChain and why were they introduced?",
        "expected_lectures": ["10", "11", "10", "11"],
        "expected_keywords": ["runnable", "lcel", "invoke"],
        "history": [],
    },
    {
        "id": "Q08",
        "question": "Which Document Loaders are covered for loading PDFs and web pages?",
        "expected_lectures": ["12", "12"],
        "expected_keywords": ["loader", "pdf", "web", "document"],
        "history": [],
    },
    {
        "id": "Q09",
        "question": "Why are Text Splitters important and how does RecursiveCharacterTextSplitter work?",
        "expected_lectures": ["13"],
        "expected_keywords": ["splitter", "chunk", "recursive", "character"],
        "history": [],
    },
    {
        "id": "Q10",
        "question": "What is a Vector Store and how does ChromaDB work in LangChain?",
        "expected_lectures": ["14"],
        "expected_keywords": ["vector", "chroma", "embedding", "store"],
        "history": [],
    },
    {
        "id": "Q11",
        "question": "What are Retrievers and how is MMR different from similarity search?",
        "expected_lectures": ["15"],
        "expected_keywords": ["retriever", "mmr", "similarity", "search"],
        "history": [],
    },
    {
        "id": "Q12",
        "question": "What is Retrieval Augmented Generation (RAG) and what problem does it solve?",
        "expected_lectures": ["16"],
        "expected_keywords": ["rag", "retrieval", "augmented", "hallucinat", "context"],
        "history": [],
    },
    {
        "id": "Q13",
        "question": "How is the YouTube chatbot built using LangChain?",
        "expected_lectures": ["17"],
        "expected_keywords": ["youtube", "transcript", "chatbot", "chunk"],
        "history": [],
    },
    {
        "id": "Q14",
        "question": "What are Tools and Tool Calling in LangChain?",
        "expected_lectures": ["18", "19"],
        "expected_keywords": ["tool", "bind", "call", "agent"],
        "history": [],
    },
    {
        "id": "Q15",
        "question": "How do you run open-source LLMs locally using Ollama?",
        "expected_lectures": ["21"],
        "expected_keywords": ["ollama", "local", "model", "pull"],
        "history": [],
    },
    # --- 5 Multi-Turn Follow-up Questions (Testing Pronoun Query Rewriting) ---
    {
        "id": "Q16",
        "question": "How do you create it with Pydantic?",
        "expected_lectures": ["7", "07"],
        "expected_keywords": ["pydantic", "structured", "schema", "basemodel"],
        "history": [
            {"role": "user", "content": "What is structured output in LangChain?"},
            {"role": "assistant", "content": "Structured output lets an LLM return data matching a schema."},
        ],
    },
    {
        "id": "Q17",
        "question": "Why is it better than a simple character splitter?",
        "expected_lectures": ["13"],
        "expected_keywords": ["recursive", "separator", "paragraph", "chunk"],
        "history": [
            {"role": "user", "content": "Tell me about RecursiveCharacterTextSplitter."},
            {"role": "assistant", "content": "RecursiveCharacterTextSplitter splits text recursively using separators."},
        ],
    },
    {
        "id": "Q18",
        "question": "How does it reduce redundancy in retrieved chunks?",
        "expected_lectures": ["15"],
        "expected_keywords": ["mmr", "diversity", "redundan", "marginal"],
        "history": [
            {"role": "user", "content": "Explain Maximal Marginal Relevance (MMR) retriever."},
            {"role": "assistant", "content": "MMR balances relevance to the query with diversity among results."},
        ],
    },
    {
        "id": "Q19",
        "question": "What are the main steps in building it?",
        "expected_lectures": ["16", "17"],
        "expected_keywords": ["index", "retriev", "augment", "generat", "chunk"],
        "history": [
            {"role": "user", "content": "What is a RAG pipeline?"},
            {"role": "assistant", "content": "RAG combines document retrieval with LLM generation."},
        ],
    },
    {
        "id": "Q20",
        "question": "How does the LLM decide when to invoke them?",
        "expected_lectures": ["18", "19", "20"],
        "expected_keywords": ["tool", "agent", "react", "bind_tools", "argument"],
        "history": [
            {"role": "user", "content": "What are Tools and Agents in LangChain?"},
            {"role": "assistant", "content": "Tools give LLMs external capabilities, and Agents orchestrate them."},
        ],
    },
]

CITATION_RE = re.compile(r"\[Lecture\s+\d+\s+at\s+\d{2}:\d{2}\]|\[Source:\s*[^\]]+\]")


async def find_target_workspace():
    """Pick the public demo workspace (or first workspace with chunks)."""
    ws = await db.workspaces.find_one({"is_public": True})
    if ws:
        return str(ws["_id"]), ws.get("name", "Public Workspace")

    sample_chunk = await db.chunks.find_one({})
    if sample_chunk:
        return str(sample_chunk["workspace_id"]), "Sample Workspace"

    raise RuntimeError("No workspaces or chunks found in MongoDB to evaluate.")


async def evaluate():
    ws_id, ws_name = await find_target_workspace()
    chunk_count = await db.chunks.count_documents({"workspace_id": ws_id})
    doc_count = await db.documents.count_documents({"workspace_id": ws_id})
    print(f"Evaluating workspace: '{ws_name}' (id={ws_id})")
    print(f"Indexed documents: {doc_count} | Total vector chunks: {chunk_count}\n")

    results = []
    hits = 0
    cited = 0
    ttfts = []
    totals = []
    search_times = []

    for tc in TEST_CASES:
        t_start = time.perf_counter()

        # 1. Conditional pronoun condensation
        condensed_query = tc["question"]
        did_condense = False
        if tc["history"] and needs_condensation(tc["question"]):
            did_condense = True
            condensed_query = await asyncio.to_thread(condense_query, tc["question"], tc["history"])

        # 2. Embed query
        t_emb0 = time.perf_counter()
        query_vec = await asyncio.to_thread(embed_query, condensed_query)
        emb_ms = (time.perf_counter() - t_emb0) * 1000

        # 3. Vector search
        t_vs0 = time.perf_counter()
        pipeline = [
            {
                "$vectorSearch": {
                    "index": "vector_index",
                    "path": "embedding",
                    "queryVector": query_vec,
                    "numCandidates": 50,
                    "limit": 5,
                    "filter": {"workspace_id": ws_id},
                }
            },
            {
                "$project": {
                    "text": 1,
                    "video_number": 1,
                    "lecture_number": 1,
                    "start_time": 1,
                    "source": 1,
                    "has_timestamps": 1,
                    "score": {"$meta": "vectorSearchScore"},
                }
            },
        ]
        chunks = await db.chunks.aggregate(pipeline).to_list(5)
        vs_ms = (time.perf_counter() - t_vs0) * 1000
        search_times.append(vs_ms)

        # Check Hit@5
        retrieved_lecs = []
        combined_text = ""
        for c in chunks:
            lec_raw = str(c.get("video_number") or c.get("lecture_number") or "").lstrip("0") or "0"
            retrieved_lecs.append(lec_raw)
            combined_text += " " + (c.get("text") or "").lower()

        expected_lecs_norm = {l.lstrip("0") or "0" for l in tc["expected_lectures"]}
        lec_hit = bool(set(retrieved_lecs) & expected_lecs_norm)
        kw_hit = any(kw in combined_text for kw in tc["expected_keywords"])
        is_hit = lec_hit
        if is_hit:
            hits += 1

        # 4. Build prompt & stream LLM response
        context_str = ""
        for c in chunks:
            raw_lec = c.get("video_number") or c.get("lecture_number") or "01"
            try:
                lec = f"{int(raw_lec):02d}"
            except (ValueError, TypeError):
                lec = str(raw_lec)
            mins, secs = divmod(int(c.get("start_time", 0)), 60)
            context_str += f"[Lecture {lec} at {mins:02d}:{secs:02d}] {c.get('text', '')}\n\n"

        system_prompt = (
            "You are an AI teaching and knowledge assistant grounded in course and lecture recordings.\n"
            "Follow these response rules:\n"
            "1. DOCUMENT/LECTURE PRIORITY: If the question can be answered using the provided lecture context below, "
            "answer thoroughly and ALWAYS cite source timestamps inline using the exact format [Lecture XX at MM:SS] "
            "(for example: [Lecture 19 at 11:30]). Never use 'Lecture N/A'.\n"
            "2. GENERAL KNOWLEDGE FALLBACK: If the question is not covered in the recordings, answer using general knowledge.\n\n"
            f"Context:\n{context_str}"
        )
        messages = [
            {"role": "system", "content": system_prompt},
            {"role": "user", "content": tc["question"]},
        ]

        t_llm0 = time.perf_counter()
        first_token_ms = None
        reply_parts = []
        for token in chat_completion_stream(messages, temperature=0.0):
            if first_token_ms is None:
                first_token_ms = (time.perf_counter() - t_start) * 1000
            reply_parts.append(token)
        total_ms = (time.perf_counter() - t_start) * 1000

        reply = "".join(reply_parts)
        has_citation = bool(CITATION_RE.search(reply))
        if has_citation:
            cited += 1

        if first_token_ms is not None:
            ttfts.append(first_token_ms)
        totals.append(total_ms)

        status = "HIT " if is_hit else "MISS"
        cite_str = "CITED" if has_citation else "NO-CITE"
        print(
            f"[{tc['id']}] {status} | {cite_str} | cond={did_condense} | "
            f"vs={vs_ms:.0f}ms | ttft={first_token_ms or 0:.0f}ms | total={total_ms:.0f}ms | "
            f"lecs={retrieved_lecs}"
        )
        results.append({
            "id": tc["id"],
            "question": tc["question"],
            "condensed_query": condensed_query if did_condense else None,
            "retrieved_lectures": retrieved_lecs,
            "hit_at_5": is_hit,
            "keyword_hit": kw_hit,
            "has_citation": has_citation,
            "embed_ms": round(emb_ms, 1),
            "vector_search_ms": round(vs_ms, 1),
            "ttft_ms": round(first_token_ms or 0, 1),
            "total_ms": round(total_ms, 1),
        })

        # Small pause to respect Groq free-tier rate limits
        await asyncio.sleep(0.5)

    n = len(TEST_CASES)
    summary = {
        "workspace_name": ws_name,
        "documents": doc_count,
        "chunks": chunk_count,
        "total_questions": n,
        "retrieval_hit_rate_at_5_pct": round((hits / n) * 100, 1),
        "citation_compliance_pct": round((cited / n) * 100, 1),
        "median_vector_search_ms": round(statistics.median(search_times), 1),
        "median_ttft_ms": round(statistics.median(ttfts), 1) if ttfts else 0,
        "mean_ttft_ms": round(statistics.mean(ttfts), 1) if ttfts else 0,
        "median_total_ms": round(statistics.median(totals), 1),
        "results": results,
    }

    with open("eval_results.json", "w", encoding="utf-8") as f:
        json.dump(summary, f, indent=2)

    print("\n=== EVALUATION SUMMARY ===")
    print(f"Questions evaluated     : {n}")
    print(f"Retrieval Hit@5         : {hits}/{n} ({summary['retrieval_hit_rate_at_5_pct']}%)")
    print(f"Citation compliance     : {cited}/{n} ({summary['citation_compliance_pct']}%)")
    print(f"Median vector search    : {summary['median_vector_search_ms']} ms")
    print(f"Median TTFT (end-to-end): {summary['median_ttft_ms']} ms (mean {summary['mean_ttft_ms']} ms)")
    print(f"Median total response   : {summary['median_total_ms']} ms")
    print("Saved detailed results to backend/eval_results.json")


if __name__ == "__main__":
    asyncio.run(evaluate())
