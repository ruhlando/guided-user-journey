# file: vector_store.py

import os
import json
import time
import asyncio
import random
import chromadb
from openai import AsyncOpenAI
import argparse
import dotenv
from chromadb.config import Settings

dotenv.load_dotenv()

# ========= CONFIG =========
FARM_API_KEY = os.getenv("FARM_API_KEY")
if not FARM_API_KEY:
    raise SystemExit("FARM_API_KEY is missing. export FARM_API_KEY=...")

EMB_BASE_URL   = "https://aoai-farm.bosch-temp.com/api/openai/deployments/askbosch-prod-farm-openai-text-embedding-3-small"
EMB_DEPLOYMENT = "askbosch-prod-farm-openai-text-embedding-3-small"
API_VERSION    = "2024-10-21"

CHROMA_HOST = "localhost"
CHROMA_PORT = 8000
COLLECTION_NAME = os.getenv("COLLECTION", "etas_docs")
BATCH_SIZE = int(os.getenv("BATCH_SIZE", "128"))
DB_PATH = "./chroma_db"  # For local persistent ChromaDB (if used)
# ==========================

# Initialize clients once and reuse them
#client = OpenAI(
#    api_key="dummy",
#    base_url=EMB_BASE_URL,
#    default_headers={"genaiplatform-farm-subscription-key": FARM_API_KEY},
#)
#chroma_client = chromadb.HttpClient(host=CHROMA_HOST, port=CHROMA_PORT)
# ==============================================================================
# === USE THIS FOR LOCAL CHROMA DB!(CHECK! DB_PATH=...) ===
# ==============================================================================
#chroma_client = chromadb.PersistentClient(path=DB_PATH)
#collection = chroma_client.get_or_create_collection(
#    name=COLLECTION_NAME,
#    metadata={"hnsw:space": "cosine"},
#)

print("✅ Vector Store Service (Module Loaded). Clients will be created on-demand.")


async def embed_texts(texts, max_retries=3):
    """Embeddings via LLM Farm using the OpenAI SDK (Azure-style)."""
    try:
        client = AsyncOpenAI(
            api_key="dummy",
            base_url=EMB_BASE_URL,
            default_headers={"genaiplatform-farm-subscription-key": FARM_API_KEY},
        )
    except Exception as e:
        print(f"🔥 Failed to create OpenAI client in embed_texts: {e}")
        raise
    print(f"🧠 Requesting embeddings for batch of {len(texts)} text(s)...")
    for attempt in range(max_retries):
        try:
            resp = await client.embeddings.create(
                input=texts,
                model=EMB_DEPLOYMENT,
                extra_query={"api-version": API_VERSION},
            )
            rows = sorted(resp.data, key=lambda x: x.index)
            if not rows:
                raise ValueError("Embedding response has no data rows")
            emb_dim = len(rows[0].embedding)
            print(f"✅ Received {len(rows)} embedding(s). Dim={emb_dim}")
            return [row.embedding for row in rows]
        except Exception as e:
            if attempt == max_retries - 1:
                print("❌ Embedding request failed after retries.")
                raise
            backoff = min(4.0, 1.0 * (2 ** attempt)) + random.uniform(0, 0.25)
            print(f"🌩️ Retry in {backoff:.1f}s (attempt {attempt+1}/{max_retries}): {e}")
            await asyncio.sleep(backoff)

async def get_chroma_collection():
    """
    Helper function to connect to ChromaDB on-demand.
    Ensures thread-safety for async execution.
    """

    client_settings = Settings(
            anonymized_telemetry=False
        )

    try:
        chroma_client = chromadb.AsyncHttpClient(
            host=CHROMA_HOST,
            port=CHROMA_PORT,
            settings=client_settings
            )
        #Test connection
        await chroma_client.heartbeat() 

        collection = await chroma_client.get_or_create_collection(
            name=COLLECTION_NAME,
            metadata={"hnsw:space": "cosine"},
        )
        return collection
    except Exception as e:
        print(f"🔥 Failed to connect to ChromaDB ({CHROMA_HOST}:{CHROMA_PORT}): {e}")
        # Re-raise the exception so the caller (e.g., the agent) knows it failed
        raise ConnectionError(f"Failed to connect to ChromaDB: {e}")

async def search_etas_documents(query_text: str, k: int = 5, where: dict = None) -> list[dict]:
    """
    Performs a semantic search in the ChromaDB for ETAS documents.
    Returns a list of search result dictionaries.
    """

    try:
        # Get a fresh collection object for this thread
        collection = await get_chroma_collection()
    except Exception as e:
        print(f"🔥 search_etas_documents failed to connect: {e}")
        # Return a clear error message to the agent
        return [{"id": "error", "score": 0, "document": str(e), "meta": {"name": "ChromaDB Connection Error"}}]

    print(f"🔎 Searching for: {query_text!r} (k={k}, where={where})")
    print(f"🧠 Embedding query...")
    q_emb = (await embed_texts([query_text]))[0]
    
    res = await collection.query(
        query_embeddings=[q_emb],
        n_results=k,
        where=where or None,
    )
    
    count = len(res["ids"][0]) if res.get("ids") and res["ids"] and res["ids"][0] else 0
    print(f"📊 Retrieved {count} result(s) from Chroma.")
    
    hits = []
    for i in range(count):
        hits.append({
            "id": res["ids"][0][i],
            "score": 1 - res["distances"][0][i],
            "document": res["documents"][0][i],
            "meta": res["metadatas"][0][i],
        })
    return hits

# --- Functions for indexing (can be kept for the CLI) ---

def build_embed_text(item: dict) -> str:
    parts = [
        item.get("name") or "",
        item.get("label_name") or "",
        item.get("label_description") or "",
        " ".join(item.get("tags") or []),
        str(item.get("product") or ""),
        str(item.get("version") or ""),
        str(item.get("type") or ""),
        str(item.get("topic") or ""),
        str(item.get("date") or ""),
    ]
    return " | ".join(p.strip() for p in parts if p and str(p).strip())

def upsert_batch(collection, items):
    print(f"⬆️  Upserting batch with {len(items)} item(s)...")
    ids = []
    docs = []
    metas = []
    for it in items:
        ids.append(it["id"])
        docs.append(build_embed_text(it))
        metas.append({
            "name": it.get("name"),
            "product": it.get("product"),
            "version": it.get("version"),
            "type": it.get("type"),
            "topic": it.get("topic"),
            "date": it.get("date"),
            "tags": (", ".join(it.get("tags") or []) or None),
            "id": it.get("id"),
        })
    embeddings = embed_texts(docs)
    collection.upsert(ids=ids, documents=docs, embeddings=embeddings, metadatas=metas)
    print("✅ Upsert complete.")

def index_all(items):
    print(f"🚀 Starting indexing of {len(items)} item(s)...")
    try:
        # Get a collection instance for the indexing process
        collection = get_chroma_collection()
    except Exception as e:
        print(f"🔥 Indexing failed: Cannot connect to ChromaDB. {e}")
        return
    total = len(items)
    for i in range(0, total, BATCH_SIZE):
        batch = items[i:i+BATCH_SIZE]
        print(f"📥 indexing {i+1}-{i+len(batch)} / {total}")
        upsert_batch(collection, batch)
        time.sleep(0.2)
    print(f"📈 Count(after)={collection.count()}")
    print("✅ Indexing done.")

# ----- CLI: index or query -----
def cli():
    parser = argparse.ArgumentParser(prog="vector_store", description="Index and query Chroma DB")
    sub = parser.add_subparsers(dest="cmd", required=True)
    sp_i = sub.add_parser("index", help="index INPUT_JSON into Chroma")
    sp_i.add_argument("--input", default="ergebnisse_valide.json", help="path to enriched JSON")
    sp_q = sub.add_parser("query", help="semantic query")
    sp_q.add_argument("text", help="query text")
    sp_q.add_argument("-k", type=int, default=5, help="number of results (default: 5)")
    sp_q.add_argument("--where", help='metadata filter as JSON, e.g. \'{"product":"ASCET"}\'')
    args = parser.parse_args()
    if args.cmd == "index":
        with open(args.input, "r", encoding="utf-8") as f:
            items = json.load(f)
        index_all(items)
    elif args.cmd == "query":
        where = json.loads(args.where) if args.where else None
        hits = search_etas_documents(args.text, k=args.k, where=where)
        print(f"🔎 {len(hits)} result(s) for: {args.text!r}")
        for h in hits:
            meta = h["meta"]
            print(f"- {h['score']:.3f} | {meta.get('name')} | product={meta.get('product')}")

if __name__ == "__main__":
    print("🎛️ Running Vector Store in CLI mode.")
    cli()