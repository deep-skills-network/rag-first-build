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


def respond(question, history):
    answer, chunks = ask(question)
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
