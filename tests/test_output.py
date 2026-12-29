import csv
import json
import output


def test_merge_dedupe_combines_fields_and_sources():
    existing = [{
        "name": "Acme",
        "website": "https://acme.com",
        "emails": [],
        "description": "Original desc",
        "sources": ["wikidata"],
        "status": "partial",
    }]
    new_records = [{
        "name": "Acme",
        "website": "https://acme.com",
        "emails": ["hi@acme.com"],
        "description": "",
        "sources": ["official"],
        "status": "ok",
    }]
    merged = output.merge_dedupe(existing, new_records)
    assert len(merged) == 1
    assert merged[0]["description"] == "Original desc"
    assert merged[0]["emails"] == ["hi@acme.com"]
    assert merged[0]["sources"] == ["wikidata", "official"]
    assert merged[0]["status"] == "ok"


def test_write_json_and_csv_relative_filename(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    records = [{
        "name": "Acme",
        "website": "https://acme.com",
        "emails": ["a@acme.com", "b@acme.com"],
        "status": "ok",
    }]
    output.write_json(records, "companies.json")
    output.write_csv(records, "companies.csv")

    assert json.loads((tmp_path / "companies.json").read_text(encoding="utf-8"))[0]["name"] == "Acme"
    with (tmp_path / "companies.csv").open(encoding="utf-8") as f:
        rows = list(csv.DictReader(f))
    assert rows[0]["emails"] == "a@acme.com; b@acme.com"
