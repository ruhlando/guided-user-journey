# file: pdf_search_service.py

import os
import chromadb
import time
import random
import json
import argparse
from typing import List, Optional
from dotenv import load_dotenv
import requests

# LangChain Imports
from langchain_core.embeddings import Embeddings
from langchain_core.documents import Document
from langchain_community.vectorstores import Chroma
from langchain_community.document_loaders import PyMuPDFLoader
from langchain_text_splitters import RecursiveCharacterTextSplitter

# OpenAI SDK for LLM Farm
from openai import OpenAI


# ========= CONFIGURATION =========
load_dotenv()

FARM_API_KEY = os.getenv("FARM_API_KEY")
if not FARM_API_KEY:
    raise SystemExit("FARM_API_KEY is missing. export FARM_API_KEY=...")

# LLM Farm (SDK) config for embeddings
EMB_BASE_URL = "https://aoai-farm.bosch-temp.com/api/openai/deployments/askbosch-prod-farm-openai-text-embedding-3-small"
EMB_DEPLOYMENT = "askbosch-prod-farm-openai-text-embedding-3-small"
API_VERSION = "2024-10-21"

# OpenAI SDK client (uses base_url + custom header for the farm key)
client = OpenAI(
    api_key="dummy",
    base_url=EMB_BASE_URL,
    default_headers={"genaiplatform-farm-subscription-key": FARM_API_KEY},
)

PDF_FOLDER = "./faq_downloads"
CHROMA_HOST = "localhost"
CHROMA_PORT = 8000
COLLECTION_NAME = "pdf_collection"
DB_PATH = "./chroma_db"  # For local persistent ChromaDB (if used)

# --- HTTP HEADERS for token request ---
HEADERS = {
    "User-Agent": "Mozilla/5.0",
    "Accept": "application/json, text/plain, */*",
    "Content-Type": "application/json",
    "Origin": "https://www.etas.com",
    "Referer": "https://www.etas.com/",
    "Connection": "keep-alive",
}

TOKEN_URL = "https://dxf-services.bosch.com/dxf-download-service-2-0-0/v1/dxf-etas-v5/etas/file/{{id}}/download?watermarkingEnabled=false"

# --- END CONFIGURATION ---


class LLMFarmEmbeddings(Embeddings):
    """
    Custom LangChain Embedding Wrapper for the company's
    LLM Farm (Azure-Style API).
    """
    def __init__(self, client, deployment_name, api_version, max_retries=3):
        self.client = client
        self.deployment_name = deployment_name
        self.api_version = api_version
        self.max_retries = max_retries
        print("✅ LLMFarmEmbeddings wrapper initialized.")

    def embed_documents(self, texts: List[str]) -> List[List[float]]:
        print(f"🧠 (LLM Farm) Requesting embeddings for batch of {len(texts)} text(s)...")
        for attempt in range(self.max_retries):
            try:
                resp = self.client.embeddings.create(
                    input=texts,
                    model=self.deployment_name,
                    extra_query={"api-version": self.api_version},
                )
                rows = sorted(resp.data, key=lambda x: x.index)
                if not rows:
                    raise ValueError("Embedding response contains no data rows")

                emb_dim = len(rows[0].embedding)
                print(f"✅ (LLM Farm) {len(rows)} embedding(s) received. Dim={emb_dim}")
                return [row.embedding for row in rows]
            except Exception as e:
                if attempt == self.max_retries - 1:
                    print("❌ (LLM Farm) Embedding request failed after retries.")
                    raise
                backoff = min(4.0, 1.0 * (2**attempt)) + random.uniform(0, 0.25)
                print(f"🌩️ (LLM Farm) Retry in {backoff:.1f}s (Attempt {attempt+1}/{self.max_retries}): {e}")
                time.sleep(backoff)
        return []

    def embed_query(self, text: str) -> List[float]:
        print("🧠 (LLM Farm) Requesting embedding for single search query...")
        embeddings_list = self.embed_documents([text])
        return embeddings_list[0]


def get_vector_store() -> Optional[Chroma]:
    print(f"[Info] Connecting to ChromaDB on {CHROMA_HOST}:{CHROMA_PORT}...")
    try:
        chroma_client = chromadb.HttpClient(host=CHROMA_HOST, port=CHROMA_PORT)
        chroma_client.heartbeat()
    except Exception as e:
        print(f"ERROR: Connection to ChromaDB on {CHROMA_HOST}:{CHROMA_PORT} failed.")
        return None

# ==============================================================================
# === USE THIS FUNCTION FOR LOCAL CHROMA DB!(CHECK! DB_PATH=...) ===
# ==============================================================================

#ef get_vector_store() -> Optional[Chroma]:
#    print(f"[Info] Connecting to ChromaDB on {DB_PATH}...")
#   try:
#       chroma_client = chromadb.PersistentClient(path=DB_PATH)
#       chroma_client.heartbeat()
#   except Exception as e:
#       print(f"ERROR: Connection to ChromaDB on {DB_PATH}failed.")
#       return None


    embeddings = LLMFarmEmbeddings(client=client, deployment_name=EMB_DEPLOYMENT, api_version=API_VERSION)
    vector_store = Chroma(
        client=chroma_client,
        collection_name=COLLECTION_NAME,
        embedding_function=embeddings,
    )
    print(f"[Info] Successfully connected to collection: '{COLLECTION_NAME}'")
    return vector_store

def process_folder_and_store_batchwise(pdf_folder_path: str):
    abs_pdf_folder = os.path.abspath(pdf_folder_path)
    if not os.path.isdir(abs_pdf_folder):
        print(f"ERROR: The folder '{abs_pdf_folder}' was not found.")
        return

    with open(f"./etas_data_total.json", "r", encoding="utf-8") as f_json:
        json_data = json.load(f_json)
    if json_data is None:
        print("ERROR: Could not load ETAS data for metadata enrichment.")
        return
    print(f"--- Starting processing of folder: {abs_pdf_folder} ---")
    vector_store = get_vector_store()
    if vector_store is None:
        return

    for filename in os.listdir(abs_pdf_folder):
        if filename.lower().endswith(".pdf"):
            full_path = os.path.join(abs_pdf_folder, filename)
            print(f"\n--- Processing: {filename} ---")
            try:
                loader = PyMuPDFLoader(full_path)
                docs_per_page = loader.load()
                text_splitter = RecursiveCharacterTextSplitter(chunk_size=1000, chunk_overlap=200)
                chunks_this_pdf = text_splitter.split_documents(docs_per_page)

                for i, chunk in enumerate(chunks_this_pdf):
                    chunk.metadata['source'] = filename
                    chunk.metadata['id'] = next((d['id'] for d in json_data if d['name'] == filename), 'unknown')
                    if chunk.metadata['id'] == 'unknown':
                        print(f"  [Warning] No matching ETAS metadata found for '{filename}'.")
                    chunk.metadata['chunk_index_in_doc'] = i

                if chunks_this_pdf:
                    print(f"  > Adding {len(chunks_this_pdf)} chunks to ChromaDB...")
                    vector_store.add_documents(chunks_this_pdf)
            except Exception as e:
                print(f"  [ERROR] Processing {filename} failed. Skipping. Error: {e}")

def query_database(query_text: str, k: int, where_str: Optional[str]):
    # This function is now primarily for CLI testing.
    # The agent will use the new `answer_from_pdfs` function.
    vector_store = get_vector_store()
    if vector_store is None:
        return

    where_filter = json.loads(where_str) if where_str else None
    print(f"\n--- Searching for (k={k}): '{query_text}' ---")
    
    initial_results: List[Document] = vector_store.similarity_search(query=query_text, k=k, filter=where_filter)
    if not initial_results:
        print("No results found.")
        return
    
    print("\n" + "="*40)
    print("--- CLI TEST: FINAL CONTEXT FOR LLM AGENT ---")
    print("="*40 + "\n")
    print(initial_results[0].page_content)


# ==============================================================================
# === NEW FUNCTION FOR AGENT INTEGRATION ===
# ==============================================================================

def answer_from_pdfs(query: str, k: int = 3) -> str:
    """
    This is the main function for the agent to call.
    It takes a user's question, performs the search, builds a context
    window, and returns the result as a single string for the LLM.
    """
    print(f"📄 PDF Service: Received query '{query}'. Starting search...")
    
    vector_store = get_vector_store()
    if vector_store is None:
        return "Error: Could not connect to the PDF vector database."

    try:
        # Step 1: Retrieve the most relevant documents
        initial_results: List[Document] = vector_store.similarity_search(query=query, k=k)
        if not initial_results:
            return "No relevant information was found in the documents for this query."

        # Step 2: Build a context window around the top search result
        # This provides more context than a single chunk.
        top_doc = initial_results[0]
        source = top_doc.metadata.get('source')
        id = top_doc.metadata.get('id')
        chunk_index = top_doc.metadata.get('chunk_index_in_doc')
        
        download_url = get_download_url(id) if id else None

        context_texts = []
        
        if source is not None and chunk_index is not None:
            collection = vector_store._collection
            # Build a window of [-1, 0, +1] chunks around the best match
            for i in range(chunk_index - 1, chunk_index + 2):
                chunk_data = collection.get(
                    where={"$and": [{"source": {"$eq": source}}, {"chunk_index_in_doc": {"$eq": i}}]}
                )
                if chunk_data['documents']:
                    context_texts.append(chunk_data['documents'][0])
            
            # Combine the window into a single coherent text block
            final_context = "\n\n---\n\n".join(context_texts)

            header = f"Context from Document : {source} (Download URL: {download_url})\n\n"
            #header = f"Context from Document : {download_url})\n\n"


            print(f"✅ PDF Service: Created context window from '{source}' (ID: {id}) to return to agent.")
            return header + final_context
        else:
            # Fallback for older documents that might not have the chunk_index metadata
            print(f"⚠️ PDF Service: Top result missing 'chunk_index_in_doc'. Returning content as is.")

            header = f"Context from Document ID: {id} (Source: {source})\n\n"

            return header + top_doc.page_content

    except Exception as e:
        print(f"🔥 PDF Service Error: {e}")
        return "An error occurred while searching the PDF documents."
    
def get_download_url(id: str) -> str:
    """Fetches a download token for a given document ID."""
    url = TOKEN_URL.replace("{{id}}", id)
    print(f"Fetching download token from: {url}")
    try:
        response = requests.get(url,  headers=HEADERS)
        response.raise_for_status()
        data = response.json()
        token = data.get("token")
        if token:
            print(f"✅ Fetched download token for id '{id}'")
            return token
        else:
            print(f"❌ No download token found in response for id '{id}'")
            return None
    except requests.exceptions.RequestException as e:
        print(f"❌ Error fetching download token for id '{id}': {e}")
        return None



# --- CLI Execution ---

if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="CLI tool to index PDFs into ChromaDB and query them.")
    subparsers = parser.add_subparsers(dest="command", required=True)

    index_parser = subparsers.add_parser("index", help="Index PDFs from a specified folder.")
    index_parser.add_argument("--path", type=str, default=PDF_FOLDER)

    query_parser = subparsers.add_parser("query", help="Query the indexed vector store.")
    query_parser.add_argument("query_text", type=str)
    query_parser.add_argument("-k", type=int, default=4)
    query_parser.add_argument("--where", type=str, default=None)

    args = parser.parse_args()

    if args.command == "index":
        process_folder_and_store_batchwise(pdf_folder_path=args.path)
    elif args.command == "query":
        query_database(query_text=args.query_text, k=args.k, where_str=args.where)