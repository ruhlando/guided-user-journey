#!/usr/bin/env python
#=================================================================#
#                                                                 #
#  Kombiniertes ChromaDB Entwicklungs-Tool                        #
#                                                                 #
#=================================================================#

import chromadb
import argparse
import sys

# --- Konfiguration ---
# Verbindungsinfos (passend für deinen SSH-Tunnel)
CHROMA_HOST = "localhost"
CHROMA_PORT = 8000

def run_heartbeat():
    """Versucht, den Server zu pingen."""
    print(f"Versuche, Server auf {CHROMA_HOST}:{CHROMA_PORT} zu erreichen...")
    try:
        client = chromadb.HttpClient(host=CHROMA_HOST, port=CHROMA_PORT)
        client.heartbeat()
        print("✅ Verbindung erfolgreich! Server ist erreichbar. 🎉")
    except Exception as e:
        print(f"❌ Verbindung fehlgeschlagen: {e}")
        print("Stelle sicher, dass der ChromaDB-Server läuft und der SSH-Tunnel aktiv ist.")
        sys.exit(1) # Beendet das Skript mit einem Fehlercode

def get_client():
    """Stellt den Client bereit (nur wenn nicht nur Heartbeat gefragt ist)."""
    try:
        client = chromadb.HttpClient(host=CHROMA_HOST, port=CHROMA_PORT)
        # Kurzer Test, ob der Client wirklich funktioniert
        client.heartbeat() 
        return client
    except Exception as e:
        print(f"❌ Fehler beim Verbinden mit ChromaDB: {e}")
        print("Stelle sicher, dass der Server läuft und der Tunnel aktiv ist.")
        sys.exit(1)

def delete_collection(client, collection_name):
    """Löscht eine bestimmte Collection."""
    print(f"Versuche, Collection '{collection_name}' zu löschen...")
    try:
        client.delete_collection(name=collection_name)
        print(f"✅ Collection '{collection_name}' erfolgreich gelöscht.")
    except Exception as e:
        print(f"❌ Fehler beim Löschen der Collection '{collection_name}': {e}")

def count_items(client, collection_name):
    """Zählt die Einträge in einer Collection."""
    print(f"Zähle Einträge in '{collection_name}'...")
    try:
        collection = client.get_collection(name=collection_name)
        count = collection.count()
        print(f"✅ Sammlung '{collection_name}' enthält {count} Einträge.")
    except Exception as e:
        print(f"❌ Fehler beim Zählen in Collection '{collection_name}': {e}")

def list_items(client, collection_name, limit=10):
    """Listet die ersten 'limit' Einträge einer Collection auf."""
    print(f"Rufe die ersten {limit} Einträge von '{collection_name}' ab...")
    try:
        collection = client.get_collection(name=collection_name)
        count = collection.count()
        
        if count == 0:
            print(f"ℹ️ Sammlung '{collection_name}' ist leer.")
            return

        daten = collection.get(
            limit=limit,
            include=["metadatas", "documents"] # "embeddings" weggelassen für Übersicht
        )
        
        print(f"Zeige {len(daten['ids'])} von {count} Einträgen:\n")
        
        for i, doc in enumerate(daten['documents']):
            print(f"--- Eintrag {i+1} (ID: {daten['ids'][i]}) ---")
            print(f"  Metadaten: {daten['metadatas'][i]}")
            print(f"  Dokument:  {doc[:150]}...\n") # Zeigt die ersten 150 Zeichen

    except Exception as e:
        print(f"❌ Fehler beim Abrufen der Einträge von '{collection_name}': {e}")

def count_unique_metadata(client, collection_name, meta_field):
    """Zählt die Anzahl der einzigartigen Werte für ein bestimmtes Metadaten-Feld."""
    print(f"Zähle einzigartige Werte für Metadaten-Feld '{meta_field}' in '{collection_name}'...")
    try:
        collection = client.get_collection(name=collection_name)
        
        # Zuerst prüfen, ob die Sammlung überhaupt Einträge hat
        total_count = collection.count()
        if total_count == 0:
            print(f"ℹ️ Sammlung '{collection_name}' ist leer.")
            return

        print(f"Rufe Metadaten für {total_count} Einträge ab (kann einen Moment dauern)...")
        
        # Alle Metadaten abrufen (ohne Limit)
        # Wir brauchen nur die Metadaten, nichts anderes
        daten = collection.get(
            include=["metadatas"]
        )
        
        all_metadata = daten['metadatas']
        
        # Ein Set verwenden, um automatisch Duplikate zu filtern
        unique_values = set()
        
        items_ohne_feld = 0
        
        for meta in all_metadata:
            # Sicher prüfen, ob das Feld im Metadaten-Dict vorhanden ist
            if meta_field in meta:
                unique_values.add(meta[meta_field])
            else:
                items_ohne_feld += 1
                
        # Die Anzahl der einzigartigen Werte ist die Größe des Sets
        num_unique = len(unique_values)
        
        print(f"✅ Sammlung '{collection_name}' enthält {num_unique} einzigartige Dokumente (basierend auf Feld '{meta_field}').")
        
        if items_ohne_feld > 0:
            print(f"ℹ️ Warnung: {items_ohne_feld} von {total_count} Einträgen hatten das Feld '{meta_field}' nicht und wurden ignoriert.")

    except Exception as e:
        print(f"❌ Fehler beim Zählen der einzigartigen Metadaten in '{collection_name}': {e}")

def main():
    # --- CLI-Parser einrichten ---
    parser = argparse.ArgumentParser(description="ChromaDB Entwicklungs-Tool")
    # Ein Subparser ist nötig, um verschiedene "Befehle" (wie git pull, git commit) zu haben
    subparsers = parser.add_subparsers(dest='command', required=True, help='Auszuführender Befehl')

    # Befehl: heartbeat
    subparsers.add_parser('heartbeat', help='Prüft die Serververbindung.')

    # Befehl: delete
    delete_parser = subparsers.add_parser('delete', help='Löscht eine Collection.')
    delete_parser.add_argument('-n', '--name', required=True, help='Name der zu löschenden Collection.')

    # Befehl: count
    count_parser = subparsers.add_parser('count', help='Zählt Einträge in einer Collection.')
    count_parser.add_argument('-n', '--name', required=True, help='Name der Collection.')

    # Befehl: list
    list_parser = subparsers.add_parser('list', help='Listet die ersten Einträge einer Collection auf.')
    list_parser.add_argument('-n', '--name', required=True, help='Name der Collection.')
    list_parser.add_argument('-l', '--limit', type=int, default=10, help='Anzahl der anzuzeigenden Einträge (default: 10).')

    # Befehl: count-unique
    unique_parser = subparsers.add_parser('count-unique', help='Zählt einzigartige Werte eines Metadaten-Feldes.')
    unique_parser.add_argument('-n', '--name', required=True, help='Name der Collection.')
    unique_parser.add_argument('-m', '--metafield', required=True, help='Name des Metadaten-Feldes, das gezählt werden soll (z.B. "id").')

    args = parser.parse_args()

    # --- Befehle ausführen ---
    
    # Heartbeat braucht keine Client-Verbindung, er ist der Test
    if args.command == 'heartbeat':
        run_heartbeat()
        return # Skript hier beenden

    # Alle anderen Befehle benötigen einen Client
    client = get_client()

    if args.command == 'delete':
        # Sicherheitsabfrage
        confirm = input(f"Bist du sicher, dass du die Collection '{args.name}' unwiderruflich löschen willst? (ja/nein): ")
        if confirm.lower() == 'ja':
            delete_collection(client, args.name)
        else:
            print("Löschvorgang abgebrochen.")
            
    elif args.command == 'count':
        count_items(client, args.name)
        
    elif args.command == 'list':
        list_items(client, args.name, args.limit)

    elif args.command == 'count-unique':
        count_unique_metadata(client, args.name, args.metafield)

if __name__ == "__main__":
    main()