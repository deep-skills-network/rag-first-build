"""Reference solution: ingestion. Reproduce the problems with the root ingest.py first.

Problems 2 and 3: chunks carry roles, org and status. Problems 5 and 6: rebuild only when content changed.
"""

import hashlib
import json
import os
from pathlib import Path

from dotenv import load_dotenv
from langchain_community.vectorstores import FAISS
from langchain_core.documents import Document
from langchain_openai import OpenAIEmbeddings
from langchain_text_splitters import MarkdownTextSplitter

load_dotenv()

KNOWLEDGE_DIR = Path(os.getenv("KNOWLEDGE_DIR", "knowledge_base"))
INDEX_DIR = Path(os.getenv("SOLVED_INDEX_DIR", Path(__file__).parent / "faiss_index"))
FINGERPRINT = INDEX_DIR / "fingerprint.txt"
CHUNK_SIZE = int(os.getenv("CHUNK_SIZE", "500"))
EMBED_MODEL = "text-embedding-3-small"


def corpus_fingerprint():
    """Content hash, not mtime. Settings are included: a new chunk size also needs a rebuild."""
    h = hashlib.sha256(f"{EMBED_MODEL}|{CHUNK_SIZE}".encode())
    files = [*KNOWLEDGE_DIR.rglob("*.md"), KNOWLEDGE_DIR / "manifest.json"]
    for path in sorted(files, key=lambda p: p.relative_to(KNOWLEDGE_DIR).as_posix()):
        name, body = path.relative_to(KNOWLEDGE_DIR).as_posix().encode(), path.read_bytes()
        h.update(f"{len(name)}:{len(body)}:".encode() + name + body)
    return h.hexdigest()


def is_current():
    return FINGERPRINT.exists() and FINGERPRINT.read_text() == corpus_fingerprint()


def build_index():  # problems 5 and 6
    """Return True if it rebuilt, False if the index was already up to date."""
    if is_current():
        print("Index is up to date")
        return False
    fingerprint = corpus_fingerprint()
    splitter = MarkdownTextSplitter(chunk_size=CHUNK_SIZE, chunk_overlap=0)
    manifest = json.loads((KNOWLEDGE_DIR / "manifest.json").read_text(encoding="utf-8"))
    chunks = []
    for entry in manifest:  # a file missing from the manifest is never indexed (fail closed)
        path = KNOWLEDGE_DIR / entry["file"]
        if not path.exists():
            continue
        for n, text in enumerate(splitter.split_text(path.read_text(encoding="utf-8"))):
            # problems 2 and 3: carry access and publication data with every chunk
            meta = {k: entry[k] for k in ("roles", "org", "status")}
            chunks.append(Document(page_content=text, metadata={**meta, "source": entry["file"], "chunk": n}))
    FAISS.from_documents(chunks, OpenAIEmbeddings(model=EMBED_MODEL)).save_local(str(INDEX_DIR))
    FINGERPRINT.write_text(fingerprint)
    print(f"Indexed {len(chunks)} chunks -> {INDEX_DIR}")
    return True


if __name__ == "__main__":
    build_index()
