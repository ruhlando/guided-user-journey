import requests
import json
import time
import sys

API_URL = "https://dxf-services.bosch.com/dxf-download-service-2-0-0/v1/dxf-etas-v5/etas/search"

headers = {
    'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64; rv:143.0) Gecko/20100101 Firefox/143.0',
    'Accept': 'application/json, text/plain, */*',
    'Accept-Language': 'de,en-US;q=0.7,en;q=0.3',
    'Referer': 'https://www.etas.com/',
    'Content-Type': 'application/json',
    'Origin': 'https://www.etas.com',
    'Connection': 'keep-alive',
}

payload = {
    "country": "ww",
    "language": "en",
    "path": "/",
    "searchParam": "",
    "pageNumber": 1,
}

def fetch_data(page_num):
    """ Send POST-request """
    try:
        # Payload for actual page
        payload['pageNumber'] = page_num
        print(f"Rufe Daten für Seite {page_num} ab...")
        
        response = requests.post(API_URL, headers=headers, json=payload, timeout=20)
        response.raise_for_status()
        return response.json()

    except requests.exceptions.RequestException as err:
        print(f"Fehler bei der Anfrage für Seite {page_num}: {err}")
        return None

if __name__ == "__main__":
    all_storage_objects = []

    # fetch first page to get total pages
    first_page_data = fetch_data(1)

    if not first_page_data:
        print("Fehler beim Abrufen der ersten Seite. Skript wird beendet.")
        sys.exit(1)

    # add objects from resposne
    initial_objects = first_page_data.get('storageObjects', [])
    if initial_objects:
        all_storage_objects.extend(initial_objects)
    
    total_pages = first_page_data.get('totalPages', 1)
    print(f"Insgesamt {total_pages} Seiten gefunden. Verarbeite alle...")

    if total_pages > 1:
        for page in range(2, total_pages + 1):
            data = fetch_data(page)
            
            if data and data.get('storageObjects'):
                all_storage_objects.extend(data.get('storageObjects', []))
            else:
                print(f"Warnung: Konnte keine Objekte für Seite {page} laden. Breche ab.")
                break

    # 3. save all objects to 
    if all_storage_objects:
        filename_total = "etas_data_total.json"
        print(f"\nSpeichere insgesamt {len(all_storage_objects)} Objekte in '{filename_total}'...")
        with open(filename_total, 'w', encoding='utf-8') as f:
            json.dump(all_storage_objects, f, ensure_ascii=False, indent=4)
        print("Speichern erfolgreich!")
    else:
        print("Keine Objekte zum Speichern gefunden.")