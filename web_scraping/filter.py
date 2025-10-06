import json

# open input file
try:
    with open('etas_data_total.json', 'r', encoding='utf-8') as f:
        input_data = json.load(f)
except FileNotFoundError:
    print("Fehler: Die Datei 'etas_data_total.json' wurde nicht gefunden.")
    print("Bitte stellen Sie sicher, dass die Datei im selben Verzeichnis wie das Skript liegt.")
    input_data = []
except json.JSONDecodeError:
    print("Fehler: Die Datei 'etas_data_total.json' enthält kein gültiges JSON.")
    input_data = []


def process_data(data):
    """
    Filters a list of objects and extracts specific fields
    for all objects that are not of type 'FOLDER'.

    Args:
        data (list): A list of dictionaries representing the JSON entries.

    Returns:
        list: A new list of dictionaries containing only the extracted data.
    """

    output_data = []

    for item in data:
        if item.get("objectType") != "FOLDER":

            labels_en = item.get("labels", {}).get("en_WW", {})

            new_item = {
                "id": item.get("id"),
                "name": item.get("name"),
                "label_name": labels_en.get("name"),
                "label_description": labels_en.get("description")
            }
            output_data.append(new_item)

    return output_data

filtered_data = process_data(input_data)

filtered = "filtered_output.json"
with open(filtered, 'w', encoding='utf-8') as f:
    json.dump(filtered_data, f, ensure_ascii=False, indent=4)
print("✅ Speichern erfolgreich!")