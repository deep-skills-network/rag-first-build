# 01 · Build a vanilla RAG from scratch — LangChain + uv + Gradio

**Goal.** Build a working RAG app — a data ingestion pipeline and a RAG app with a chat UI — from an empty folder, in about 20 minutes. No access control, no eval, no guardrails. That's deliberate: this is meant to show how little code a "vanilla" RAG actually takes, and to set up the exact same shape of problems you'll see fixed, one at a time, in [`02-six-production-problems.md`](02-six-production-problems.md).

This repository **is** the finished result of following these steps — `ingest.py` and `app.py` at the repo root are exactly the code below. You can either read through and retype it yourself, or just run what's already here (see the root `README.md`).

**Uses** the small synthetic knowledge base bundled in this repo under `knowledge_base/` — the same fixture used by the author's private, 201-chapter production-RAG course. It's intentionally tiny and synthetic (HR/finance policy documents for a fictional company) so you can read every source document yourself in a couple of minutes.

**What was verified while preparing this guide, and what wasn't:** the package resolution, the Markdown loader, the text splitter, and building/saving/reloading a FAISS index were all exercised offline using LangChain's fake embeddings (no API key needed for that). The same pipeline was then run live with a real OpenAI key (`text-embedding-3-small` and `gpt-4.1-mini`, December 2026). You need your own key, and a live model's exact wording can differ from what is quoted in these guides.

---

## 0 · Prerequisites

- [uv](https://docs.astral.sh/uv/) installed — works the same way on Windows, macOS, and Linux
- Python 3.12 (`uv python install 3.12` — or just let `uv sync` fetch it for you below)
- An OpenAI API key (`OPENAI_API_KEY`), with billing enabled on that account — this guide uses real embeddings and a real chat model on purpose, since that's what "vanilla RAG" usually means in practice
- About 20 minutes

Every command below is given once; it's identical on Windows, macOS, and Linux unless a command is explicitly marked otherwise. **Offline vs. live, for you:** Section 1 (scaffolding, `uv sync`) is fully offline. From Section 2 onward, every `uv run ...` is live — it calls the OpenAI API for real and will be billed. If a command's output doesn't match what this guide says to expect, see the **Troubleshooting** table in the root [`README.md`](../README.md) — it covers the errors you're most likely to hit (missing key, rate limits, wrong folder, `uv` not found, etc.) without repeating them here.

## 1 · Scaffold the project

```bash
uv init --name rag-first-build --python 3.12
cd rag-first-build
rm -rf src README.md   # we don't need a packaged library, just two scripts
```

Windows PowerShell, same last line:

```powershell
Remove-Item -Recurse -Force src, README.md
```

**Expect:** `uv init` prints a line like "Initialized project `rag-first-build`", and a new `rag-first-build/` folder appears with `pyproject.toml`, `README.md`, `src/`, and a `.python-version` file inside.

Edit `pyproject.toml` to drop the packaging bits uv added and add dependencies:

```toml
[project]
name = "rag-first-build"
version = "0.1.0"
description = "Vanilla RAG from scratch: LangChain ingestion + retrieval, Gradio UI."
requires-python = ">=3.12"
dependencies = [
    "faiss-cpu>=1.16.1",
    "gradio>=6.34.0",
    "langchain>=1.7.1",
    "langchain-community>=0.4.2",
    "langchain-openai>=1.8.11",
    "langchain-text-splitters>=1.2.0",
    "python-dotenv>=1.2.4",
]

[tool.uv]
package = false
```

```bash
uv sync
```

Identical on Windows, macOS, and Linux. Fully offline — no key, no network call to OpenAI.

**Expect:** a `Resolved N packages` line and no errors; a `.venv/` folder appears. If you instead see `uv: command not found` / `'uv' is not recognized`, uv isn't on your PATH yet — see the root README's Troubleshooting table.

That's the entire dependency list for a working RAG stack.

## 2 · Data ingestion pipeline — `ingest.py`

```python
"""Vanilla ingestion pipeline. No access control, no eval, on purpose."""

import os
from pathlib import Path

from dotenv import load_dotenv
from langchain_community.document_loaders import DirectoryLoader, TextLoader
from langchain_community.vectorstores import FAISS
from langchain_openai import OpenAIEmbeddings
from langchain_text_splitters import MarkdownTextSplitter

load_dotenv()

KNOWLEDGE_DIR = Path(os.getenv("KNOWLEDGE_DIR", "knowledge_base"))
INDEX_DIR = Path("faiss_index")


def build_index():
    loader = DirectoryLoader(
        str(KNOWLEDGE_DIR),
        glob="**/*.md",
        loader_cls=TextLoader,
        loader_kwargs={"encoding": "utf-8"},
    )
    docs = loader.load()
    if not docs:
        raise SystemExit(f"No Markdown files found under {KNOWLEDGE_DIR.resolve()}")

    splitter = MarkdownTextSplitter(chunk_size=500, chunk_overlap=0)
    chunks = splitter.split_documents(docs)

    store = FAISS.from_documents(chunks, OpenAIEmbeddings(model="text-embedding-3-small"))
    store.save_local(str(INDEX_DIR))
    print(f"Indexed {len(docs)} documents into {len(chunks)} chunks -> {INDEX_DIR}/")


if __name__ == "__main__":
    build_index()
```

```bash
cp .env.example .env   # fill in OPENAI_API_KEY
uv run ingest.py
```

Windows (PowerShell or Command Prompt), same first line: `copy .env.example .env`. `uv run ingest.py` is identical on every OS. **Live** — this calls the OpenAI embeddings API and will be billed (a fraction of a cent for this corpus).

Open `.env` in a text editor first and set `OPENAI_API_KEY=sk-...your-real-key...` before running `uv run ingest.py`, or it will fail with an authentication error.

Expect `Indexed 18 documents into 18 chunks -> faiss_index/`. If you see an authentication or rate-limit error instead, see the root README's Troubleshooting table — the two most common causes are the placeholder key still being in `.env`, or no billing method on the OpenAI account.

**Why 18, not some other number?** Every Markdown file here is short enough (under 500 characters) to stay as a single chunk with this splitter — so one document in, one chunk out, eighteen documents. That won't always be true: a longer document, or a smaller `chunk_size`, changes this immediately. Chunking strategy is itself a design decision with real consequences — more on that in `02-six-production-problems.md`.

## 3 · RAG app with a chat UI — `app.py`

```python
"""Vanilla RAG app. Retrieves, answers, and shows the retrieved chunks. No permission checks."""

from pathlib import Path

import gradio as gr
from dotenv import load_dotenv
from langchain_community.vectorstores import FAISS
from langchain_openai import ChatOpenAI, OpenAIEmbeddings

load_dotenv()

INDEX_DIR = Path("faiss_index")
if not INDEX_DIR.exists():
    raise SystemExit("No index found. Run: uv run ingest.py")

store = FAISS.load_local(
    str(INDEX_DIR), OpenAIEmbeddings(model="text-embedding-3-small"), allow_dangerous_deserialization=True
)
llm = ChatOpenAI(model="gpt-4.1-mini", temperature=0)

SYSTEM_PROMPT = (
    "You are the company handbook assistant. Answer the question in one sentence using only the sources below."
)


def ask(question, k=3):
    hits = store.similarity_search_with_score(question, k=k)
    sources = "\n\n".join(f"[{i+1}] {d.page_content}" for i, (d, _score) in enumerate(hits))
    prompt = f"{SYSTEM_PROMPT}\n\nSources:\n{sources}\n\nQuestion: {question}"
    answer = llm.invoke(prompt).content
    chunks = [
        {"rank": i + 1, "file": d.metadata.get("source", ""), "score": round(float(score), 4), "text": d.page_content}
        for i, (d, score) in enumerate(hits)
    ]
    return answer, chunks


with gr.Blocks(title="Vanilla RAG · LangChain") as demo:
    gr.Markdown("# Vanilla RAG (LangChain)\nNo persona, no access control, no eval — on purpose.")
    with gr.Row():
        with gr.Column(scale=2):
            question = gr.Textbox(label="Ask the handbook", value="project budget")
            ask_btn = gr.Button("Ask")
            answer_box = gr.Textbox(label="Answer", lines=4)
        with gr.Column(scale=1):
            chunks_box = gr.JSON(label="Retrieved chunks")
    ask_btn.click(lambda q: ask(q), inputs=question, outputs=[answer_box, chunks_box])

if __name__ == "__main__":
    demo.launch()
```

```bash
uv run app.py
```

Identical on every OS. **Live** — each question calls the OpenAI embeddings API (to search) and the chat API (to answer).

**Expect:** a line like `Running on local URL: http://127.0.0.1:7860` with no traceback above it. If you instead see `No index found. Run: uv run ingest.py`, Section 2 above didn't finish, or `faiss_index/` got deleted — re-run it.

Open the printed local URL and ask **"project budget"**. Watch the right-hand **Retrieved chunks** panel update alongside the answer — that's the retriever showing its work, not just the model's final text.

## 4 · The catch

Ask **"project budget"** again, and notice what *didn't* happen: nobody checked who's asking. There's no login, no role, no permission check anywhere in `app.py`. Whoever opens this page gets the same answer a finance manager would get — including numbers that, in a real company, wouldn't be public.

That's not a bug in this code specifically — it's the default shape of "vanilla" RAG. Every tutorial that stops at "ingest documents, retrieve, generate" has this same gap, because fixing it means deciding *who* is allowed to see *what*, which is a product and policy decision, not a one-line code fix.

Continue to [`02-six-production-problems.md`](02-six-production-problems.md) to see this gap, and five others like it, diagnosed and fixed one at a time — the last two you fix yourself.

## Limitations

- This is a teaching artifact, not a security boundary: no role checks, no input/output gating, no citation verification, no retry/backoff, no caching.
- Chunking strategy here (fixed-size, character-based) is one reasonable default, not *the* right answer — see `02-six-production-problems.md`, problem 4.
- Model answers are not guaranteed to be identical from run to run, even at `temperature=0`.

---

## About the mentor

**Sanjay Negi** brings 23+ years of industry experience and helps experienced software engineers and technology leaders transition into high-value AI roles, including **AI Engineer**, **Forward Deployed Engineer**, and **GenAI Architect**. He has trained more than 1,100 experienced engineers.

<p align="center">
  <img src="../assets/SkillUpWithSanjay.png" alt="SkillUp with Sanjay logo" width="60">
</p>

<p align="center">
  <a href="https://www.sanjaynegi.in" target="_blank" rel="noopener noreferrer">Website</a>
  &nbsp;&middot;&nbsp;
  <a href="https://www.linkedin.com/in/sanjay-negi-ai/" target="_blank" rel="noopener noreferrer">LinkedIn</a>
</p>
