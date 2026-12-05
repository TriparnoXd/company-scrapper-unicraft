"""Write company records to CSV and JSON files."""

import csv
import json
import os


FIELDS = [
    "name", "website", "emails", "phones",
    "linkedin", "twitter", "address", "description",
    "founded", "services", "industry",
    "tech_stack", "focus_areas", "sources", "status",
]


def load_json(path: str) -> list[dict]:
    """Load records from a JSON file, or return [] if missing/invalid."""
    try:
        with open(path, "r", encoding="utf-8") as file_handle:
            data = json.load(file_handle)
        return data if isinstance(data, list) else []
    except (FileNotFoundError, json.JSONDecodeError):
        return []


def _match_key(record: dict) -> str:
    """Return a stable key to dedupe records: website preferred, else name."""
    website = (record.get("website") or "").strip().lower()
    name = (record.get("name") or "").strip().lower()
    return website or name


def merge_dedupe(existing: list[dict], new_records: list[dict]) -> list[dict]:
    """Merge new records into existing, deduping by website/name."""
    merged: list[dict] = []
    seen: dict[str, int] = {}

    for record in existing + new_records:
        key = _match_key(record)
        if key and key in seen:
            idx = seen[key]
            base = merged[idx]
            for field in FIELDS:
                value = record.get(field)
                if value not in (None, "", []):
                    base[field] = value
            base_sources = set(base.get("sources", []))
            for src in record.get("sources", []):
                if src and src not in base_sources:
                    base.setdefault("sources", []).append(src)
                    base_sources.add(src)
            if record.get("status") == "ok":
                base["status"] = "ok"
        else:
            merged.append(dict(record))
            if key:
                seen[key] = len(merged) - 1

    return merged


def write_json(records: list[dict], path: str) -> None:
    """Write records to a JSON file with 2-space indentation."""
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "w", encoding="utf-8") as file_handle:
        json.dump(records, file_handle, indent=2, ensure_ascii=False)


def write_csv(records: list[dict], path: str) -> None:
    """Write records to a CSV file, joining list values with '; '."""
    os.makedirs(os.path.dirname(path), exist_ok=True)
    flat_records = []
    for record in records:
        flat: dict = {}
        for key in FIELDS:
            value = record.get(key, "")
            if isinstance(value, list):
                flat[key] = "; ".join(str(v) for v in value)
            else:
                flat[key] = value
        flat_records.append(flat)

    with open(path, "w", newline="", encoding="utf-8") as file_handle:
        writer = csv.DictWriter(file_handle, fieldnames=FIELDS)
        writer.writeheader()
        writer.writerows(flat_records)
