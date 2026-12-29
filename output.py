import csv
import json
import os

FIELDS = [
    "name", "website", "emails", "phones",
    "linkedin", "twitter", "address", "description",
    "founded", "services", "industry",
    "tech_stack", "focus_areas", "sources", "status",
]


def load_json(path):
    try:
        with open(path, "r", encoding="utf-8") as f:
            data = json.load(f)
        return data if isinstance(data, list) else []
    except (FileNotFoundError, json.JSONDecodeError):
        return []


def merge_dedupe(existing, new_records):
    merged = []
    by_key = {}

    for rec in existing + new_records:
        key = (rec.get("website") or "").strip().lower() or (rec.get("name") or "").strip().lower()
        if not key or key not in by_key:
            merged.append(dict(rec))
            if key:
                by_key[key] = len(merged) - 1
            continue

        base = merged[by_key[key]]
        for field in FIELDS:
            if field == "sources":
                continue
            val = rec.get(field)
            if val:
                base[field] = val

        sources = list(base.get("sources", []))
        for src in rec.get("sources", []):
            if src and src not in sources:
                sources.append(src)
        if sources:
            base["sources"] = sources

        if rec.get("status") == "ok":
            base["status"] = "ok"

    return merged


def write_json(records, path):
    folder = os.path.dirname(path)
    if folder:
        os.makedirs(folder, exist_ok=True)
    with open(path, "w", encoding="utf-8") as f:
        json.dump(records, f, indent=2, ensure_ascii=False)


def write_csv(records, path):
    folder = os.path.dirname(path)
    if folder:
        os.makedirs(folder, exist_ok=True)

    rows = []
    for rec in records:
        row = {}
        for k in FIELDS:
            val = rec.get(k, "")
            row[k] = "; ".join(str(v) for v in val) if isinstance(val, list) else val
        rows.append(row)

    with open(path, "w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=FIELDS)
        writer.writeheader()
        writer.writerows(rows)
