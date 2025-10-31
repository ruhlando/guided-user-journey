import json
import sys
import requests
from pathlib import Path

INPUT_FILENAME = sys.argv[1] if len(sys.argv) > 1 else "etas_data_total.json"
TOKEN_URL = "https://dxf-services.bosch.com/dxf-download-service-2-0-0/v1/dxf-etas-v5/etas/file/{{id}}/download?watermarkingEnabled=false"
PATH = "/faq" # The path to match for FAQ files -> change if needed
MAGIC_BYTES = b'%PDF-' # MAGIC BYTES FOR PDF FILES -> change if needed


HEADERS = {
    "User-Agent": "Mozilla/5.0",
    "Accept": "application/json, text/plain, */*",
    "Content-Type": "application/json",
    "Origin": "https://www.etas.com",
    "Referer": "https://www.etas.com/",
    "Connection": "keep-alive",
}

# --- Define Download Path ---

try:
    SCRIPT_DIR = Path(__file__).resolve().parent
except NameError:
    SCRIPT_DIR = Path.cwd()
TARGETFOLDER_NAME = "faq_downloads"

DOWNLOAD_PATH = SCRIPT_DIR.parent / TARGETFOLDER_NAME
DOWNLOAD_PATH.mkdir(parents=True, exist_ok=True)


def download_file(token, name):
    url = token
    print(f"start download from: {url}")

    filepath = DOWNLOAD_PATH / name

    try:
        response = requests.get(url, stream=True)
        response.raise_for_status()

        chunk_iterator = response.iter_content(chunk_size=8192)

        # Fetch first chunk to check magic bytes
        try:
            first_chunk = next(chunk_iterator)
        except StopIteration:
            raise Exception("File is empty.")

        # --- CCHECK MAGIC BYTES ---
        # check if first bytes match PDF magic bytes (b'%PDF-')
        if not first_chunk.startswith(MAGIC_BYTES):
            raise Exception("File does not match expected format (magic bytes mismatch).")

        # write to file
        with open(filepath, "wb") as f:
            # write first chunk
            f.write(first_chunk)
            # write remaining chunks
            for chunk in chunk_iterator:
                f.write(chunk)

        print(f"✅ Downloaded FAQ file '{name}' to '{filepath}'")
    
    except requests.exceptions.RequestException as e:
        print(f"❌ Error downloading file '{name}' from '{url}': {e}")
    except Exception as e:
        print(f"❌ An Error occured: {e}")

def fetch_token(id):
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


try:
    with open(INPUT_FILENAME, "r", encoding="utf-8") as f:
        print(f"Load FAQ from '{INPUT_FILENAME}'...")
        data = json.load(f)

    counter = 0

    for item in data:
        path = item.get("path")
        if path == PATH:
            print(f"Found FAQ-File: id={item.get('id')}, name={item.get('name')}")
            id = item.get("id")
            name = item.get("name")
            token = fetch_token(id)
            download_file(token, name)
            counter += 1
        else:
            continue
    print(f"✅ Downloaded {counter} FAQ file(s) to folder '{DOWNLOAD_PATH}'")
except Exception as e:
    print(f"❌ Error loading FAQ data from '{INPUT_FILENAME}': {e}")

