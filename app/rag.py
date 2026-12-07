"""
rag.py
------
RAG engine for the resolution suggester.

Retrieval (the "R"): embeds resolved tickets into a vector store (ChromaDB)
and finds the most similar past tickets by MEANING, not keywords.
Generation (the "G"): sends those retrieved tickets to a LOCAL LLM (via
Ollama), which drafts a grounded, cited resolution. Runs fully offline.
"""

import os
os.environ["KMP_DUPLICATE_LIB_OK"] = "True"
import sys

import pandas as pd
import chromadb
from sentence_transformers import SentenceTransformer
import ollama

# Make the project root importable so "from app..." works when running
# this file directly (python app/rag.py).
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.append(ROOT)

from app.preprocess import combine_fields  # noqa: E402

# Quieten ChromaDB's (harmless, buggy) telemetry.
os.environ["ANONYMIZED_TELEMETRY"] = "False"

KB_PATH = os.path.join(ROOT, "data", "resolved_tickets.csv")
CHROMA_DIR = os.path.join(ROOT, "chroma_store")

# The local model served by Ollama.
LLM_MODEL = "llama3.2"


# --- Embedding model (loaded once) ---
_embedder = None
_collection = None


def _get_embedder():
    """Load the local embedding model once and reuse it."""
    global _embedder
    if _embedder is None:
        _embedder = SentenceTransformer("all-MiniLM-L6-v2")
    return _embedder


def build_index():
    """
    Read the resolved tickets and store their embeddings in ChromaDB.
    Run this once (or whenever the knowledge base changes).
    """
    df = pd.read_csv(KB_PATH)
    embedder = _get_embedder()

    client = chromadb.PersistentClient(path=CHROMA_DIR)
    # Reset the collection so re-running gives a clean index.
    if "resolved_tickets" in [c.name for c in client.list_collections()]:
        client.delete_collection("resolved_tickets")
    collection = client.create_collection("resolved_tickets")

    documents, metadatas, ids, embeddings = [], [], [], []
    for _, row in df.iterrows():
        text = combine_fields(row["subject"], row["body"])
        documents.append(text)
        metadatas.append({
            "subject": row["subject"],
            "resolution": row["resolution"],
        })
        ids.append(str(row["id"]))
        embeddings.append(embedder.encode(text).tolist())

    collection.add(
        documents=documents,
        metadatas=metadatas,
        ids=ids,
        embeddings=embeddings,
    )
    print(f"Indexed {len(documents)} resolved tickets into ChromaDB.")


def _get_collection():
    """Open the existing index, caching it in memory."""
    global _collection
    if _collection is None:
        client = chromadb.PersistentClient(path=CHROMA_DIR)
        _collection = client.get_collection("resolved_tickets")
    return _collection


def find_similar(subject: str, body: str, top_k: int = 3) -> list[dict]:
    """
    Find the top_k most similar past resolved tickets for a new ticket.
    Returns a list of dicts: subject, resolution, and a similarity score.
    """
    embedder = _get_embedder()
    collection = _get_collection()

    query_text = combine_fields(subject, body)
    query_vec = embedder.encode(query_text).tolist()

    results = collection.query(query_embeddings=[query_vec], n_results=top_k)

    matches = []
    for i in range(len(results["ids"][0])):
        # Chroma returns a distance (lower = closer). Convert to a 0-1 score.
        distance = results["distances"][0][i]
        similarity = round(1 / (1 + distance), 3)
        meta = results["metadatas"][0][i]
        matches.append({
            "id": results["ids"][0][i],
            "subject": meta["subject"],
            "resolution": meta["resolution"],
            "similarity": similarity,
        })
    return matches


def _build_prompt(subject: str, body: str, matches: list[dict]) -> str:
    """
    Build the instruction we send to the LLM.

    The key idea: we give it ONLY the retrieved past resolutions and tell it
    to base its answer on them. This 'grounding' is what stops it inventing
    fixes that don't apply to our systems.
    """
    sources = ""
    for i, m in enumerate(matches, start=1):
        sources += f"\n[Source {i}] (past ticket: {m['subject']})\n{m['resolution']}\n"

    prompt = f"""You are an IT support assistant writing an internal resolution note.
Using ONLY the past resolutions provided below, write the fix as a short
numbered list of steps.

Rules:
- Output ONLY numbered steps. No greeting, no "Dear", no sign-off, no email format.
- Base every step on the sources. Do not invent steps they do not support.
- Cite the sources you use like [Source 1], [Source 2].
- If the sources do not cover the problem, say so in one line and recommend escalating.
- Keep it to 3-5 concise steps.

NEW TICKET
Subject: {subject}
Description: {body}

PAST RESOLUTIONS
{sources}

RESOLUTION STEPS:"""
    return prompt

def suggest_resolution(subject: str, body: str, top_k: int = 3) -> dict:
    # 1. RETRIEVE (the "R"): find similar past tickets.
    matches = find_similar(subject, body, top_k=top_k)

    if not matches:
        return {
            "draft": "No similar past tickets found. Escalate to a human agent.",
            "sources": [],
        }

    # NEW: confidence gate for retrieval.
    # If even the best match is weak, don't let the LLM improvise — escalate.
    best_score = matches[0]["similarity"]
    if best_score < 0.45:
        return {
            "draft": (
                "⚠️ No sufficiently similar past ticket was found "
                f"(best match only {best_score:.0%} similar). "
                "This looks like a new type of issue — escalating to a human agent "
                "is recommended rather than relying on an automated suggestion."
            ),
            "sources": matches,  # still show them so the agent can judge
        }

    # 2. GENERATE (the "G"): ask the local model to draft from those matches.
    prompt = _build_prompt(subject, body, matches)

    try:
        response = ollama.chat(
            model=LLM_MODEL,
            messages=[{"role": "user", "content": prompt}],
        )
        draft = response["message"]["content"].strip()
    except Exception as e:
        # If the model call fails, fall back gracefully instead of crashing.
        draft = (
            "Could not generate a suggestion right now. "
            f"Here are the most similar past resolutions instead.\n(Error: {e})"
        )

    return {"draft": draft, "sources": matches}

def add_resolved_to_index(ticket_id: int, subject: str, body: str, resolution: str):
    """
    Add one newly-resolved ticket into the existing knowledge base.

    This is the feedback loop: when an admin resolves a ticket, its fix
    becomes searchable, so future similar tickets can be suggested this
    resolution. Seed tickets and resolved tickets live in one index.
    """
    embedder = _get_embedder()
    collection = _get_collection()

    text = combine_fields(subject, body)
    # Prefix the id so resolved tickets never clash with seed ids.
    doc_id = f"resolved-{ticket_id}"

    collection.add(
        documents=[text],
        metadatas=[{"subject": subject, "resolution": resolution}],
        ids=[doc_id],
        embeddings=[embedder.encode(text).tolist()],
    )
    print(f"Added resolved ticket #{ticket_id} to the knowledge base.")

def summarize_ticket(subject: str, body: str) -> str:
    """
    Condense a ticket into a one-line summary using the local LLM.
    Useful for quick scanning and agent handoffs.
    """
    prompt = f"""Summarize the following IT support ticket in ONE short sentence
(maximum 20 words). Capture the core problem only. Do not add greetings,
explanations, or suggested fixes.

Subject: {subject}
Description: {body}

One-line summary:"""

    try:
        response = ollama.chat(
            model=LLM_MODEL,
            messages=[{"role": "user", "content": prompt}],
        )
        summary = response["message"]["content"].strip()
        # Keep it to one line in case the model adds extra.
        return summary.split("\n")[0].strip()
    except Exception as e:
        return f"(Could not summarize: {e})"


# --- Quick manual test ---
if __name__ == "__main__":
    print("Building index...")
    build_index()
    print("\nGenerating a resolution for a new VPN ticket:\n")
    result = suggest_resolution(
        "VPN not connecting",
        "The VPN keeps timing out when I work remotely.",
    )
    print("SUGGESTED RESOLUTION:\n")
    print(result["draft"])
    print("\n--- Based on these past tickets: ---")
    for s in result["sources"]:
        print(f"  [{s['similarity']}] {s['subject']}")