"""Search the rescued sample pages by what they say, through the Pinecone connector.

One document index holds one document per page of each sample file. A file run again replaces its pages, so the
newest run is the one a search finds. Only public sample runs are added: never a person's own file.
"""
import time

import httpx

from . import gateway

INDEX = "asprinted-pages"
HEADERS = {"X-Pinecone-Api-Version": "2026-10"}
DOCS = f"/indexes/{INDEX}/namespaces/__default__/documents"
MAX_QUERY = 200


class SearchError(RuntimeError):
    pass


def client():
    try:
        return httpx.Client(base_url=gateway.base("pinecone"), headers=HEADERS, timeout=30)
    except gateway.GatewayError as e:
        raise SearchError(str(e)) from e


def ensure_index(pc):
    """Make the index once. The connector can create an index but not delete one, so this name never changes."""
    reply = pc.get(f"/indexes/{INDEX}")
    if reply.status_code == 404:
        made = pc.post("/indexes", json={
            "name": INDEX,
            "deployment": {"deployment_type": "managed", "cloud": "aws", "region": "us-east-1"},
            "schema": {"fields": {"body": {"type": "string", "full_text_search": {"language": "en", "stemming": True}}}}})
        if made.status_code not in (200, 201, 409):
            raise SearchError(f"Pinecone would not create the search index: {made.status_code} {made.text[:200]}")
        reply = pc.get(f"/indexes/{INDEX}")
    for _ in range(30):
        if reply.status_code == 200 and reply.json().get("status", {}).get("ready"):
            return
        time.sleep(4)
        reply = pc.get(f"/indexes/{INDEX}")
    raise SearchError("The search index is not ready yet. Try again in a minute.")


def add(run_id, file, sha256, pages):
    """Pages arrive as [{"page": 1, "text": "..."}] from the bench. Returns how many Pinecone took."""
    documents = [{"_id": f"{sha256[:24]}-p{p['page']}", "body": p["text"], "file": file, "run_id": run_id,
                  "page": p["page"]} for p in pages if p["text"].strip()]
    if not documents:
        return 0
    with client() as pc:
        ensure_index(pc)
        reply = pc.post(f"{DOCS}/upsert", json={"documents": documents})
        if reply.status_code == 502:  # right after the index is made, the gateway may not know its address yet
            time.sleep(15)
            reply = pc.post(f"{DOCS}/upsert", json={"documents": documents})
        if reply.status_code not in (200, 202):
            raise SearchError(f"Pinecone did not take the pages: {reply.status_code} {reply.text[:200]}")
        return reply.json().get("upserted_count", len(documents))


def find(query, top=5):
    """The best pages for the words, best first, each with its file, page, run and a short piece of its text."""
    query = " ".join(query.split())[:MAX_QUERY]
    if not query:
        return []
    with client() as pc:
        reply = pc.post(f"{DOCS}/search", json={"include_fields": ["file", "page", "run_id", "body"],
                                                "score_by": [{"type": "text", "fields": ["body"], "query": query}],
                                                "top_k": top})
        if reply.status_code == 404:
            return []
        if reply.status_code != 200:
            raise SearchError(f"Pinecone could not search just now: {reply.status_code}.")
    return [{"id": m["_id"], "score": round(m.get("_score", 0), 3), "file": m.get("file"), "page": int(m.get("page") or 0),
             "run_id": m.get("run_id"), "piece": piece(m.get("body", ""), query)} for m in reply.json().get("matches", [])]


def piece(body, query, width=220):
    """A short window of the page around the longest word of the query that appears in it."""
    lower = body.lower()
    found = sorted((w.lower() for w in query.split() if len(w) > 3 and w.lower() in lower), key=len, reverse=True)
    start = max(0, lower.find(found[0]) - width // 3) if found else 0
    return ("" if start == 0 else "... ") + body[start:start + width].strip() + (" ..." if start + width < len(body) else "")
