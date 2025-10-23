import os
import json
import time
import random
import chromadb
from chromadb.config import Settings
from chromadb import PersistentClient
from openai import OpenAI

# ========= CONFIG =========
# set your farm key (env var recommended: export FARM_API_KEY=... )
FARM_API_KEY = os.getenv("FARM_API_KEY")
if not FARM_API_KEY:
    raise SystemExit("FARM_API_KEY is missing. export FARM_API_KEY=...")

# LLM Farm (SDK) config for embeddings
EMB_BASE_URL   = "https://aoai-farm.bosch-temp.com/api/openai/deployments/askbosch-prod-farm-openai-text-embedding-3-small"
EMB_DEPLOYMENT = "askbosch-prod-farm-openai-text-embedding-3-small"
API_VERSION    = "2024-10-21"  # from company example

# OpenAI SDK client (uses base_url + custom header for the farm key)
client = OpenAI(
    api_key="dummy",  # not used by farm; header carries the real key
    base_url=EMB_BASE_URL,
    default_headers={"genaiplatform-farm-subscription-key": FARM_API_KEY},
)
CHROMA_CLIENT = None

INPUT_JSON = os.getenv("INPUT_JSON", "ergebnisse_valide.json")
CHROMA_DIR = os.getenv("CHROMA_DIR", "./chroma")
COLLECTION_NAME = os.getenv("COLLECTION", "etas_docs")
BATCH_SIZE = int(os.getenv("BATCH_SIZE", "128"))
# ==========================

print(f"🔧 Config → CHROMA_DIR='{CHROMA_DIR}', COLLECTION='{COLLECTION_NAME}', BATCH_SIZE={BATCH_SIZE}")
print(f"🌐 Using LLM Farm embeddings via SDK: {EMB_BASE_URL} (deployment: {EMB_DEPLOYMENT}, api-version={API_VERSION})")

def build_embed_text(item: dict) -> str:
    """Create a compact, searchable text from your fields."""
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


def embed_texts(texts, max_retries=3):
    """Embeddings via LLM Farm using the OpenAI SDK (Azure-style)."""
    print(f"🧠 Requesting embeddings for batch of {len(texts)} text(s)...")
    for attempt in range(max_retries):
        try:
            resp = client.embeddings.create(
                input=texts,
                model=EMB_DEPLOYMENT,                 # deployment name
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
            time.sleep(backoff)

# LOKAL Variante: Chroma als PersistentClient auf dem Dateisystem
def get_collection():
    global CHROMA_CLIENT
    print(f"📦 Opening Chroma at '{CHROMA_DIR}'...")
    if CHROMA_CLIENT is None:
        # ✅ persistent on disk
        CHROMA_CLIENT = PersistentClient(path=CHROMA_DIR)
    collection = CHROMA_CLIENT.get_or_create_collection(
        name=COLLECTION_NAME,
        metadata={"hnsw:space": "cosine"},
    )
    print(f"📚 Using collection '{COLLECTION_NAME}'. Count(before)={collection.count()}")
    return collection


""" # DOCKER-Compose Variante: Chroma als HTTP-Server
def get_collection():
    global CHROMA_CLIENT
    # Die CHROMA_DIR Variable wird nicht mehr gebraucht
    print("📦 Connecting to Chroma server...")
    if CHROMA_CLIENT is None:
        # ✅ Verbindung zum Chroma-Server via HTTP
        # Der Hostname 'chroma' wird durch Docker-Compose aufgelöst
        CHROMA_CLIENT = chromadb.HttpClient(host="chroma", port=8000)
    collection = CHROMA_CLIENT.get_or_create_collection(
        name=COLLECTION_NAME,
        metadata={"hnsw:space": "cosine"},
    )
    print(f"📚 Using collection '{COLLECTION_NAME}'. Count(before)={collection.count()}")
    return collection
 """

def upsert_batch(collection, items):
    print(f"⬆️  Upserting batch with {len(items)} item(s)...")
    ids = []
    docs = []
    metas = []
    for it in items:
        ids.append(it["id"])  # use your UUID as the Chroma primary key
        docs.append(build_embed_text(it))
        metas.append({
            "name": it.get("name"),
            "product": it.get("product"),
            "version": it.get("version"),
            "type": it.get("type"),
            "topic": it.get("topic"),
            "date": it.get("date"),
            # Chroma wants scalars: join list into a CSV string (or None if empty)
            "tags": (", ".join(it.get("tags") or []) or None),
            # optional: also store id in metadata if you want to filter via `where`
            "id": it.get("id"),
        })
    embeddings = embed_texts(docs)
    collection.upsert(ids=ids, documents=docs, embeddings=embeddings, metadatas=metas) # store vectors
    print("✅ Upsert complete.")


def index_all(items):
    print(f"🚀 Starting indexing of {len(items)} item(s)...")
    collection = get_collection()
    # sanity probe...
    try:
        _probe = embed_texts(["sanity probe"])[0]
        print(f"🧪 Embedding probe OK. Dim={len(_probe)}")
    except Exception as e:
        print("🛑 Embedding probe failed. Check FARM_API_KEY, deployment base_url, and api-version.")
        raise

    total = len(items)
    for i in range(0, total, BATCH_SIZE):
        batch = items[i:i+BATCH_SIZE]
        print(f"📥 indexing {i+1}-{i+len(batch)} / {total}")
        upsert_batch(collection, batch)
        time.sleep(0.2)

    print(f"📈 Count(after)={collection.count()}")
    print("✅ Indexing done.")




def search(query_text, k=5, where=None):
    """Semantic search; optional metadata filter via `where` dict."""
    print(f"🔎 Searching for: {query_text!r} (k={k}, where={where})")
    collection = get_collection()
    print(f"📈 Collection size={collection.count()}")
    print("🧠 Embedding query...")
    q_emb = embed_texts([query_text])[0]
    res = collection.query(
        query_embeddings=[q_emb],
        n_results=k,
        where=where or None,   # e.g., {"product": "ASCET"} or {"type": {"$in": ["Release Notes","User's Guide"]}}
    )
    count = len(res["ids"][0]) if res.get("ids") and res["ids"] and res["ids"][0] else 0
    print(f"📊 Retrieved {count} result(s) from Chroma.")
    hits = []
    for i in range(count):
        hits.append({
            "id": res["ids"][0][i],
            "score": 1 - res["distances"][0][i],  # cosine similarity approx
            "document": res["documents"][0][i],
            "meta": res["metadatas"][0][i],
        })
    return hits


# ----- CLI: index or query -----
import argparse

def cli():
    parser = argparse.ArgumentParser(prog="chroma_demo", description="Index and query Chroma locally")
    sub = parser.add_subparsers(dest="cmd", required=True)

    sp_i = sub.add_parser("index", help="index INPUT_JSON into Chroma")
    sp_i.add_argument("--input", default=INPUT_JSON, help="path to enriched JSON (default: env INPUT_JSON)")

    sp_q = sub.add_parser("query", help="semantic query")
    sp_q.add_argument("text", help="query text")
    sp_q.add_argument("-k", type=int, default=5, help="number of results (default: 5)")
    sp_q.add_argument("--where", help='metadata filter as JSON, e.g. \'{"product":"ASCET"}\'')

    args = parser.parse_args()

    if args.cmd == "index":
        path = args.input
        print(f"📄 Loading items from '{path}'...")
        with open(path, "r", encoding="utf-8") as f:
            items = json.load(f)
        if not isinstance(items, list):
            items = [items]
        print(f"🧾 Loaded {len(items)} item(s). Starting index…")
        index_all(items)
        print("✅ Indexed", len(items), "items into Chroma at", CHROMA_DIR)

    elif args.cmd == "query":
        where = json.loads(args.where) if args.where else None
        hits = search(args.text, k=args.k, where=where)
        print(f"🔎 {len(hits)} result(s) for: {args.text!r}")
        for h in hits:
            meta = h["meta"]
            print(f"- {h['score']:.3f} | {meta.get('name')} | id={h['id']} | "
                  f"product={meta.get('product')} | type={meta.get('type')}")


if __name__ == "__main__":
    cli()