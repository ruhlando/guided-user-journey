# file: agent.py


import fitz  # PyMuPDF
import os
import chromadb
import time
import random
import json  # Added for parsing the --where argument
import argparse  # Added for CLI functionality
from typing import List, Optional
from dotenv import load_dotenv

# LangChain Imports
from langchain_core.embeddings import Embeddings
from langchain_core.documents import Document
from langchain_community.vectorstores import Chroma
from langchain_community.document_loaders import PyMuPDFLoader
from langchain_text_splitters import RecursiveCharacterTextSplitter

# OpenAI SDK for LLM Farm
from openai import OpenAI


# ========= CONFIG =========
load_dotenv()

FARM_API_KEY = os.getenv("FARM_API_KEY")
if not FARM_API_KEY:
    raise SystemExit("FARM_API_KEY is missing. export FARM_API_KEY=...")

# LLM Farm (SDK) config for embeddings
EMB_BASE_URL = "https://aoai-farm.bosch-temp.com/api/openai/deployments/askbosch-prod-farm-openai-text-embedding-3-small"
EMB_DEPLOYMENT = "askbosch-prod-farm-openai-text-embedding-3-small"
API_VERSION = "2024-10-21"  # from company example

# OpenAI SDK client (uses base_url + custom header for the farm key)
client = OpenAI(
    api_key="dummy",  # not used by farm; header carries the real key
    base_url=EMB_BASE_URL,
    default_headers={"genaiplatform-farm-subscription-key": FARM_API_KEY},
)


# --- CONFIGURATION FOR THIS SCRIPT ---
PDF_FOLDER = "../faq_downloads"  # Default folder, can be overridden by CLI
CHROMA_HOST = "localhost"
CHROMA_PORT = 8000
COLLECTION_NAME = "pdf_collection"

# --- END CONFIGURATION ---


class LLMFarmEmbeddings(Embeddings):
    """
    Custom LangChain Embedding Wrapper for the company's
    LLM Farm (Azure-Style API).
    """

    def __init__(self, client, deployment_name, api_version, max_retries=3):
        """Initializes the wrapper with your client data."""
        self.client = client
        self.deployment_name = deployment_name
        self.api_version = api_version
        self.max_retries = max_retries
        print("✅ LLMFarmEmbeddings wrapper initialized.")

    def embed_documents(self, texts: List[str]) -> List[List[float]]:
        """
        This is the core function that LangChain calls for indexing.
        """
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
                print(
                    f"🌩️ (LLM Farm) Retry in {backoff:.1f}s (Attempt {attempt+1}/{self.max_retries}): {e}"
                )
                time.sleep(backoff)

        # Should never be reached due to 'raise' above
        return []

    def embed_query(self, text: str) -> List[float]:
        """
        This is used for *searching* (e.g., in query_database).
        We simply call the batch function with just one text.
        """
        print("🧠 (LLM Farm) Requesting embedding for single search query...")
        embeddings_list = self.embed_documents([text])
        return embeddings_list[0]


# --- Helper Function: Image Detection ---

def create_image_lookup(pdf_path: str) -> set:
    """
    Scans the PDF and creates a set of page numbers (0-based)
    that contain images.
    """
    image_pages = set()
    try:
        doc = fitz.open(pdf_path)
        for page_index, page in enumerate(doc):
            if page.get_images():
                image_pages.add(page_index)
        doc.close()
        return image_pages
    except Exception as e:
        print(f"  [Warning] Could not check '{pdf_path}' for images: {e}")
        return image_pages

# --- Helper Function: Get Vector Store ---

def get_vector_store() -> Optional[Chroma]:
    """
    Connects to ChromaDB and initializes the embedding model.
    Returns the Chroma vector store object or None on failure.
    """
    print(f"[Info] Connecting to ChromaDB on {CHROMA_HOST}:{CHROMA_PORT}...")
    try:
        # The Chroma client itself (not the LLM Farm client)
        chroma_client = chromadb.HttpClient(host=CHROMA_HOST, port=CHROMA_PORT)
        chroma_client.heartbeat()
    except Exception as e:
        print(f"ERROR: Connection to ChromaDB on {CHROMA_HOST}:{CHROMA_PORT} failed.")
        print("Make sure the DB is running AND the SSH tunnel is active.")
        print(f"Details: {e}")
        return None

    # Initialize our custom embedding class
    try:
        embeddings = LLMFarmEmbeddings(
            client=client,  # The globally defined client
            deployment_name=EMB_DEPLOYMENT,
            api_version=API_VERSION,
        )
    except NameError:
        print("ERROR: The 'client' variable was not initialized globally.")
        return None

    # Get or create the Collection (Vector Store)
    vector_store = Chroma(
        client=chroma_client,
        collection_name=COLLECTION_NAME,
        embedding_function=embeddings,  # Pass our custom wrapper here!
    )
    print(f"[Info] Successfully connected to collection: '{COLLECTION_NAME}'")
    return vector_store


# --- Main Logic: Indexing ---

def process_folder_and_store_batchwise(pdf_folder_path: str):
    """
    Processes PDFs from the given folder one by one and adds their
    chunks to ChromaDB to save memory.
    """

    abs_pdf_folder = os.path.abspath(pdf_folder_path)
    if not os.path.isdir(abs_pdf_folder):
        print(
            f"ERROR: The folder '{abs_pdf_folder}' (from '{pdf_folder_path}') was not found."
        )
        return

    print(f"--- Starting processing of folder: {abs_pdf_folder} ---")


    vector_store = get_vector_store()
    if vector_store is None:
        print("Halting indexing due to connection error.")
        return

    total_chunks_added = 0

    for filename in os.listdir(abs_pdf_folder):
        if filename.lower().endswith(".pdf"):
            full_path = os.path.join(abs_pdf_folder, filename)
            print(f"\n--- Processing: {filename} ---")

            try:
                pages_with_images = create_image_lookup(full_path)
                loader = PyMuPDFLoader(full_path)
                docs_per_page = loader.load()

                text_splitter = RecursiveCharacterTextSplitter(
                    chunk_size=1000, chunk_overlap=200
                )
                chunks_this_pdf = text_splitter.split_documents(docs_per_page)

                for i, chunk in enumerate(chunks_this_pdf):

                    chunk.metadata['source'] = filename

                    chunk.metadata['chunk_index_in_doc'] = i
                    
                    page_index = chunk.metadata.get('page')
                    if page_index is not None:
                        chunk.metadata['has_image'] = page_index in pages_with_images
                    else:
                        chunk.metadata['has_image'] = False

                if chunks_this_pdf:
                    print(f"  > Adding {len(chunks_this_pdf)} chunks to ChromaDB...")
                    vector_store.add_documents(chunks_this_pdf)
                    total_chunks_added += len(chunks_this_pdf)
                    print("  > Done.")
                else:
                    print(f"  > No text chunks found in '{filename}'.")

            except Exception as e:
                print(
                    f"  [ERROR] Processing {filename} failed. Skipping. Error: {e}"
                )
                continue

    print(f"\n[Finished] Total {total_chunks_added} new chunks added in this run.")
    print("IMPORTANT: You have added new metadata. Make sure you are using a clean collection or have re-indexed all documents.")


# --- Main Logic: Querying ---

def query_database(query_text: str, k: int, where_str: Optional[str]):
    """
    Performs similarity search and then applies "windowing" to the
    top result to create a more coherent context for an LLM agent.
    """
    
    vector_store = get_vector_store()
    if vector_store is None:
        print("Halting query due to connection error.")
        return

    where_filter = None
    if where_str:
        try:
            where_filter = json.loads(where_str)
            print(f"[Info] Applying metadata filter: {where_filter}")
        except json.JSONDecodeError:
            print(f"ERROR: Invalid JSON format for --where argument. Ignoring filter.")
            where_filter = None

    print(f"\n--- Searching for (k={k}): '{query_text}' ---")
    
    try:
        # 1. Retrieve the top-k documents as usual
        initial_results: List[Document] = vector_store.similarity_search(
            query=query_text, 
            k=k, 
            filter=where_filter
        )

        if not initial_results:
            print("No results found.")
            return

        # --- CONTEXT AUGMENTATION (Windowing) ---
        
        # This set will track which chunks we've already included
        # We use a tuple (source, chunk_index) as a unique key
        processed_chunks = set()
        
        # This list will hold the final text blocks for the LLM
        context_blocks = []

        # 2. Process the TOP-1 result with high priority (build the window)
        top_doc = initial_results[0]
        source = top_doc.metadata.get('source')
        chunk_index = top_doc.metadata.get('chunk_index_in_doc')

        window_texts = []
        window_metadatas = [] # Store metadatas for the final print

        # Check if the document has the required metadata to build a window
        if source is not None and chunk_index is not None:
            # We have the metadata, let's find neighbors
            print(f"[Info] Top result is from '{source}', chunk {chunk_index}. Building window...")
            
            # Get the raw chromadb collection object from the LangChain wrapper
            collection = vector_store._collection
            
            # Try to get the PREVIOUS chunk
            prev_index = chunk_index - 1
            prev_chunk_data = collection.get(
                where={
                    "$and": [
                        {"source": {"$eq": source}},
                        {"chunk_index_in_doc": {"$eq": prev_index}}
                    ]
                }
            )
            if prev_chunk_data['documents']:
                window_texts.append(prev_chunk_data['documents'][0])
                window_metadatas.append(prev_chunk_data['metadatas'][0])
                processed_chunks.add((source, prev_index))

            # Add the TOP chunk
            window_texts.append(top_doc.page_content)
            window_metadatas.append(top_doc.metadata)
            processed_chunks.add((source, chunk_index))

            # Try to get the NEXT chunk
            next_index = chunk_index + 1
            next_chunk_data = collection.get(
                where={
                    "$and": [
                        {"source": {"$eq": source}},
                        {"chunk_index_in_doc": {"$eq": next_index}}
                    ]
                }
            )
            if next_chunk_data['documents']:
                window_texts.append(next_chunk_data['documents'][0])
                window_metadatas.append(next_chunk_data['metadatas'][0])
                processed_chunks.add((source, next_index))
            
            # Combine the window into a single text block
            context_blocks.append(("\n\n---\n\n".join(window_texts), window_metadatas))

        else:
            # Fallback: No 'chunk_index_in_doc'. Just use the top doc as-is.
            print(f"[Warning] Top result from '{source}' is missing 'chunk_index_in_doc' metadata. Cannot build window. (Did you re-index?)")
            context_blocks.append((top_doc.page_content, [top_doc.metadata]))
            processed_chunks.add((source, chunk_index)) # Still mark it as processed


        # 3. Process the REST of the k-1 results
        if k > 1:
            for doc in initial_results[1:]:
                source = doc.metadata.get('source')
                chunk_index = doc.metadata.get('chunk_index_in_doc')
                
                # Check if this chunk is *already* part of our window
                if (source, chunk_index) not in processed_chunks:
                    # It's a new, relevant chunk. Add it as its own block.
                    context_blocks.append((doc.page_content, [doc.metadata]))
                    processed_chunks.add((source, chunk_index))
        
        # 4. Format and print the final context for the LLM agent
        print("\n" + "="*40)
        print("--- FINAL CONTEXT FOR LLM AGENT ---")
        print("="*40 + "\n")

        for i, (text_block, metas) in enumerate(context_blocks):
            # Create a summary of sources for this block
            source_info = "Multiple"
            if len(set(m.get('source', 'N/A') for m in metas)) == 1:
                source_info = metas[0].get('source', 'N/A')
            
            # Create a summary of pages
            pages = sorted(list(set(m.get('page', -1) + 1 for m in metas))) # +1 for 1-based index
            page_info = ", ".join(map(str, pages))
            
            print(f"--- CONTEXT BLOCK {i+1} ---")
            print(f"[Source: {source_info} | Page(s): {page_info}]")
            print(text_block)
            print("\n")
        
        print("="*40)
        print("--- END OF CONTEXT ---")
        print("="*40)


    except Exception as e:
        print(f"An error occurred during the search: {e}")
        import traceback
        traceback.print_exc()


# --- Execution ---

if __name__ == "__main__":
    parser = argparse.ArgumentParser(
        description="CLI tool to index PDFs into ChromaDB and query them."
    )
    subparsers = parser.add_subparsers(
        dest="command", required=True, help="Available commands"
    )

    index_parser = subparsers.add_parser(
        "index", help="Index PDFs from a specified folder."
    )
    index_parser.add_argument(
        "--path",
        type=str,
        default=PDF_FOLDER,
        help=f"Path to the folder containing PDFs. Default: {PDF_FOLDER}",
    )

    query_parser = subparsers.add_parser(
        "query", help="Query the indexed vector store."
    )
    query_parser.add_argument(
        "query_text", type=str, help="The search query text."
    )
    query_parser.add_argument(
        "-k",
        type=int,
        default=4,
        help="Number of results to return. Default: 4",
    )
    query_parser.add_argument(
        "--where",
        type=str,
        default=None,
        help="Metadata filter in JSON format (e.g., '{\"has_image\": true}')",
    )

    args = parser.parse_args()

    if args.command == "index":
        process_folder_and_store_batchwise(pdf_folder_path=args.path)
    elif args.command == "query":
        query_database(
            query_text=args.query_text, 
            k=args.k, 
            where_str=args.where
        )