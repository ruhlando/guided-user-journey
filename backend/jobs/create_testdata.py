import json

input_filename = 'etas_data_total.json'
output_filename = 'etas_data_TEST.json'

test_data = []
count = 20
try:
    with open(input_filename, 'r', encoding='utf-8') as infile:
        input_data = json.load(infile)
except FileNotFoundError:
    print(f"❌ FEHLER: Die Datei '{input_filename}' wurde nicht gefunden.")

for i in range (0,count):
  test_data.append(input_data[i])

try:
    with open(output_filename, 'w', encoding='utf-8') as outfile:
        json.dump(test_data, outfile, indent=4, ensure_ascii=False)
        print(f"✅ Daten erfolgreich extrahiert und in '{output_filename}' gespeichert!")
except Exception as e:
    print(f"Ein unerwarteter Fehler ist aufgetreten: {e}")