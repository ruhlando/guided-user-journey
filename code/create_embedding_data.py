import os
import json
import time
import requests

# ================== LLM Farm (OpenAI-compatible) ==================
FARM_API_KEY = os.getenv("FARM_API_KEY", "8ca007570cc24e1fbf8c0c8de7fffe8f")  # <— put your key here or set env var
# GPT-4o-mini deployment URL from your mail:
API_URL = (
    "https://aoai-farm.bosch-temp.com/"
    "api/openai/deployments/askbosch-prod-farm-openai-gpt-4o-mini-2024-07-18/"
    "chat/completions?api-version=2024-08-01-preview"
)

HEADERS = {
    "Content-Type": "application/json",
    # custom header required by LLM Farm:
    "genaiplatform-farm-subscription-key": FARM_API_KEY,
}
# =================================================================

# IO files
INPUT_FILENAME = os.getenv("INPUT_JSON", "gefilterte_daten_erweitert.json")
VALID_OUTPUT_FILENAME = os.getenv("OUTPUT_JSON_VALID", "ergebnisse_valide.json")
INVALID_OUTPUT_FILENAME = os.getenv("OUTPUT_JSON_INVALID", "ergebnisse_invalide.json")

if not FARM_API_KEY or FARM_API_KEY == "xyzzy":
    print("⚠️ Hinweis: Du nutzt den Default-API-Key-Platzhalter. Setze FARM_API_KEY oder trage deinen Key oben ein.")

# ------------------ Prompt ------------------
def build_prompt(item: dict) -> str:
    data_for_prompt = {
        "name": item.get("name", ""),
        "label_name": item.get("label_name", ""),
        "label_description": item.get("label_description", ""),
    }
    input_json_string = json.dumps(data_for_prompt, indent=2, ensure_ascii=False)

    prompt = f"""
You are an expert AI assistant for data extraction. Analyze the given input JSON and return a single valid JSON object with EXACTLY these keys:
- product
- version
- type
- topic
- date

Rules:
1) Decide whether it is a Product Document or General Content.
2) If Product Document → fill product/version/type and set topic/date to null.
3) If General Content → fill topic/date and set product/version/type to null.
4) If a value is unknown, use null.
5) Output JSON ONLY (no extra text).

Example:
Input:
{{
  "name": "10282_RTA-OSEK_S12XMW_PDS_v4.0.0.pdf",
  "label_name": "(en) RTA-OSEK V4.0.1 Port Data Sheet for the Freescale S12X with Metrowerks Compiler"
}}
Output:
{{
  "product": "RTA-OSEK",
  "version": "4.0.1",
  "type": "Port Data Sheet",
  "topic": null,
  "date": null
}}

Now process this input:
{input_json_string}
"""
    return prompt.strip()

# ------------------ LLM Farm call ------------------
def call_llm(prompt_text: str) -> str:
    payload = {
        "messages": [{"role": "user", "content": prompt_text}],
        # Ask for strict JSON back:
        "response_format": {"type": "json_object"},
        "temperature": 0.1,
        "max_tokens": 200,
    }
    resp = requests.post(API_URL, headers=HEADERS, json=payload, timeout=60)
    # Raise on HTTP error → caller will catch and log
    resp.raise_for_status()
    data = resp.json()
    # OpenAI-compatible shape:
    if not data.get("choices"):
        raise ValueError(f"No choices in response: {data}")
    return data["choices"][0]["message"]["content"]

# ------------------ Load Input ------------------
try:
    with open(INPUT_FILENAME, 'r', encoding='utf-8') as infile:
        input_data = json.load(infile)
except FileNotFoundError:
    print(f"❌ FEHLER: Die Datei '{INPUT_FILENAME}' wurde nicht gefunden.")
    raise SystemExit(1)
except json.JSONDecodeError:
    print(f"❌ FEHLER: '{INPUT_FILENAME}' enthält kein gültiges JSON.")
    raise SystemExit(1)

if not isinstance(input_data, list):
    input_data = [input_data]

valid_results = []
invalid_results = []

# ------------------ Process ------------------
for item in input_data:
    print(f"\n--- Verarbeite: {item.get('name', 'Unbekannter Eintrag')} ---")
    prompt = build_prompt(item)

    try:
        result_text = call_llm(prompt)

        # Expect pure JSON because of response_format, but add a tiny fallback for code fences.
        try:
            parsed = json.loads(result_text)
        except json.JSONDecodeError:
            cleaned = result_text.strip()
            if cleaned.startswith("```json"):
                cleaned = cleaned[len("```json"):].strip()
            if cleaned.startswith("```"):
                cleaned = cleaned[len("```"):].strip()
            if cleaned.endswith("```"):
                cleaned = cleaned[:-3].strip()
            parsed = json.loads(cleaned)

        # Ensure all expected keys exist
        REQUIRED = ["product", "version", "type", "topic", "date"]
        parsed = {**{k: None for k in REQUIRED}, **parsed}

        merged_item = item.copy()
        merged_item.update(parsed)
        valid_results.append(merged_item)

    except Exception as e:
        invalid_results.append({"original_item": item, "error": str(e)})

    time.sleep(0.4)  # gentle pacing

# ------------------ Save Output ------------------
with open(VALID_OUTPUT_FILENAME, 'w', encoding='utf-8') as outfile:
    json.dump(valid_results, outfile, indent=4, ensure_ascii=False)

print(f"\n--- Verarbeitung abgeschlossen ---")
print(f"✅ {len(valid_results)} valide Ergebnisse wurden in '{VALID_OUTPUT_FILENAME}' gespeichert.")

if invalid_results:
    with open(INVALID_OUTPUT_FILENAME, 'w', encoding='utf-8') as outfile:
        json.dump(invalid_results, outfile, indent=4, ensure_ascii=False)
    print(f"❌ {len(invalid_results)} invalide Einträge wurden zur Überprüfung in '{INVALID_OUTPUT_FILENAME}' gespeichert.")
else:
    print("Es gab keine invaliden Einträge.")
