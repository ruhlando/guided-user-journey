import json
import sys

# Defaults (can be overridden via CLI)
input_filename = sys.argv[1] if len(sys.argv) > 1 else "etas_data_total.json"
output_filename = sys.argv[2] if len(sys.argv) > 2 else "gefilterte_daten_erweitert.json"

# Preferred languages for labels (first match wins)
LANG_FALLBACK = ("en_WW", "en_US", "de_DE")

# Format: 'new key in output': ('path', 'to', 'value')
# You can put integers in the path to index lists.
BASE_FIELDS = {
    "id": ("id",),
    "name": ("name",),
    "tags": ("metadata", "tags"),  # list or dict; will be copied as-is
    "timestamp": ("metadata", "dateCreated"),
}

def get_nested_value(obj, path):
    """
    Get a nested value from dict/list by following 'path', which may contain
    strings (dict keys) and integers (list indexes). Returns None if any step fails.
    """
    cur = obj
    for key in path:
        if isinstance(key, int):
            if isinstance(cur, list) and 0 <= key < len(cur):
                cur = cur[key]
            else:
                return None
        else:
            if isinstance(cur, dict) and key in cur:
                cur = cur[key]
            else:
                return None
    return cur

def first_non_none(obj, *paths):
    """Return the first non-None value found by trying multiple paths."""
    for p in paths:
        val = get_nested_value(obj, p)
        if val is not None:
            return val
    return None

# Build label fields with language fallbacks
def build_label_fields():
    fields = dict(BASE_FIELDS)
    # name
    fields["label_name"] = None
    # description
    fields["label_description"] = None

    # Create prioritized paths for name/description
    name_paths = tuple(("labels", lang, "name") for lang in LANG_FALLBACK)
    desc_paths = tuple(("labels", lang, "description") for lang in LANG_FALLBACK)

    fields["label_name_paths"] = name_paths
    fields["label_description_paths"] = desc_paths
    return fields

try:
    with open(input_filename, "r", encoding="utf-8") as infile:
        original_data = json.load(infile)

    if not isinstance(original_data, list):
        original_data = [original_data]

    fields = build_label_fields()

    filtered = []
    for obj in original_data:
        fo = {}
        # simple base fields
        for out_key, path in BASE_FIELDS.items():
            val = get_nested_value(obj, path)
            if val is not None:
                fo[out_key] = val

        # labels with fallback
        ln = first_non_none(obj, *fields["label_name_paths"])
        ld = first_non_none(obj, *fields["label_description_paths"])
        if ln is not None:
            fo["label_name"] = ln
        if ld is not None:
            fo["label_description"] = ld

        if fo:
            filtered.append(fo)

    with open(output_filename, "w", encoding="utf-8") as outfile:
        json.dump(filtered, outfile, indent=4, ensure_ascii=False)

    print(f"✅ Extracted {len(filtered)} records → '{output_filename}'")
    print(f"   Source objects: {len(original_data)}")

except FileNotFoundError:
    print(f"❌ Error: input file '{input_filename}' not found.")
except json.JSONDecodeError:
    print(f"❌ Error: file '{input_filename}' is not valid JSON.")
except Exception as e:
    print(f"Unexpected error: {e}")