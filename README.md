# Company Discovery Web Scraper

A Python CLI tool that discovers companies and extracts structured information from the web.
Given a search query or seed URLs, it extracts company name, contact info, social profiles,
tech stack, and more — outputting clean CSV and JSON files.

## Features Implemented

- **Level 1 — Basic Extraction**: Company name, website URL, emails, phone numbers
- **Level 2 — Medium Extraction**: LinkedIn/Twitter links, address, description, founding year, services, industry
- **Level 3 (partial) — Advanced**: Technology stack detection, focus areas
- **Small-site crawler**: Follows up to 2 same-domain `about`/`contact` links per company
- **Search**: DuckDuckGo HTML scraping (no API key needed)
- **Input flexibility**: `--query`, `--urls`, or `--file`
- **Rate limiting**: Configurable delay (default 1s) between requests
- **Logging**: Console + `scraper.log` file
- **Error handling**: One bad page never stops the whole run
- **CLI**: argparse with `--help`, summary on completion
- **Output**: CSV and JSON in `sample_output/`
- **Tests**: `pytest` suite (no network in tests)

## Extraction Levels Chosen

| Level | Fields |
|-------|--------|
| Basic (Level 1) | name, website, emails, phones |
| Medium (Level 2) | linkedin, twitter, address, description, founded, services, industry |
| Advanced (Level 3, partial) | tech_stack, focus_areas |

## Setup

```bash
pip install -r requirements.txt
```

## Run

```bash
# run the web interface
py web.py

# Search by query
python main.py --query "cloud computing startups in Europe"

# Provide seed URLs directly (writes to output/companies.csv + .json)
python main.py --urls https://example.com https://python.org

# Load URLs from a file
python main.py --file my_urls.txt --delay 2.0

# Append results to the existing output file instead of overwriting
python main.py --names Freshworks PayPal --append
```

### CLI Options

| Flag | Default | Description |
|------|---------|-------------|
| `--query TEXT` | — | Search query (mutually exclusive with `--urls`/`--file`) |
| `--urls URL...` | — | One or more seed URLs |
| `--file FILE` | — | File with one URL per line |
| `--limit N` | 10 | Max companies to scrape from search |
| `--out DIR` | `output` | Output directory (single canonical dir; default: `output`) |
| `--delay SECONDS` | 1.0 | Delay between HTTP requests |
| `--append` | off | Merge into existing output instead of overwriting |

## Test

```bash
pytest -q
```

## Sample Output

See [`output/`](output/) for `companies.csv` and `companies.json`.

All runs write to a single `output/` directory by default (overwriting the previous run). Use `--append` to merge new results into the existing file instead of overwriting.

## Design Decisions & Assumptions

- **Search**: DuckDuckGo HTML endpoint (`html.duckduckgo.com/html/`) — no API key required.
  Results depend on DuckDuckGo availability; `--urls` is the reliable fallback.
- **Parsing**: BeautifulSoup with `html.parser` only — no JavaScript rendering (Selenium/Playwright are out of scope).
- **Tech detection**: Heuristic signature matching against HTML text and response headers.
- **Extraction**: Heuristics-based (regex, meta tags, JSON-LD, heading text) — not ML-based.
- **Rate limiting**: Fixed 1-second delay between requests (`--delay` to change).
- **robots.txt**: Not enforced (out of scope); noted here as an assumption.
- **Competitors/market positioning**: Not implemented (out of scope per instructions).
- **External enrichment APIs**: Not implemented (out of scope).
- **Data format**: One flat `dict` per company; lists joined with `"; "` in CSV, kept as lists in JSON.
- **Missing data**: Returns empty string or empty list — never invents data.
