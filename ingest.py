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
