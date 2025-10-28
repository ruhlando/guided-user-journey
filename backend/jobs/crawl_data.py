import requests
import json

API_URL = "https://dxf-services.bosch.com/dxf-download-service-2-0-0/v1/dxf-etas-v5/etas/search"

HEADERS = {
    "User-Agent": "Mozilla/5.0",
    "Accept": "application/json, text/plain, */*",
    "Content-Type": "application/json",
    "Origin": "https://www.etas.com",
    "Referer": "https://www.etas.com/",
    "Connection": "keep-alive",
}

def fetch_data(session: requests.Session, page_num: int, path: str):
    """Send a POST request and return parsed JSON (or None on error)."""
    payload = {
        "country": "ww",
        "language": "en",
        "path": path,
        "searchParam": "",
        "pageNumber": page_num,
    }
    try:
        print(f"Fetching path '{path}' – page {page_num}...")
        resp = session.post(API_URL, headers=HEADERS, json=payload, timeout=20)
        resp.raise_for_status()
        return resp.json()
    except requests.exceptions.RequestException as err:
        print(f"Request error on page {page_num} (path '{path}'): {err}")
        return None

def read_folders(items):
    """Return a list of folder paths from storage objects."""
    folders = []
    for item in items or []:
        if item.get("objectType") == "FOLDER":
            path = item.get("fullPath", "")
            if path:
                folders.append(path)
    return folders

def fetch_all_for_path(session: requests.Session, path: str):
    """Fetch all pages for a given path and return all storage objects."""
    storage_objects = []

    first_page = fetch_data(session, 1, path)
    if not first_page:
        print("Failed to fetch first page. Skipping path.")
        return storage_objects

    storage_objects.extend(first_page.get("storageObjects", []))

    total_pages = max(int(first_page.get("totalPages", 1)), 1)
    print(f"Found {total_pages} page(s) for path '{path}'. Processing...")

    for page in range(2, total_pages + 1):
        data = fetch_data(session, page, path)  # keep same path
        if data and data.get("storageObjects"):
            storage_objects.extend(data["storageObjects"])
        else:
            print(f"Warning: No objects on page {page} (path '{path}'). Stopping.")
            break

    return storage_objects

def crawl_all_paths(session: requests.Session, start_paths=None):
    """Breadth-first over all folders so no nested folder is missed."""
    if start_paths is None:
        start_paths = ["/"]

    all_objects = []
    seen_paths = set()
    queue = list(start_paths)

    while queue:
        path = queue.pop(0)
        if path in seen_paths:
            continue
        seen_paths.add(path)

        objs = fetch_all_for_path(session, path)
        all_objects.extend(objs)

        # discover subfolders from the objects we just fetched
        for sub_path in read_folders(objs):
            if sub_path not in seen_paths:
                queue.append(sub_path)

    return all_objects

if __name__ == "__main__":
    session = requests.Session()

    all_storage_objects = crawl_all_paths(session, start_paths=["/"])

    if all_storage_objects:
        filename = "etas_data_total.json"
        print(f"\nSaving {len(all_storage_objects)} objects to '{filename}'...")
        with open(filename, "w", encoding="utf-8") as f:
            json.dump(all_storage_objects, f, ensure_ascii=False, indent=4)
        print("Saved successfully!")
    else:
        print("No objects to save.")
        