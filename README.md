# Company Scraper

A small Python CLI and local web UI that pulls company info from websites, DuckDuckGo search, or Wikidata/Wikipedia and saves it to JSON and CSV.

![CLI Demo](docs/cli-demo.png)

## Files

- `main.py` - CLI entry point; crawls up to 2 about/contact links per site
- `fetch.py` - HTTP GET with delay, timeout, and basic HTML checks
- `validate.py` - URL cleanup and domain deduplication
- `search.py` - DuckDuckGo HTML search (skips aggregator sites)
- `sources.py` - Wikidata and Wikipedia fallbacks for `--names`
- `extract.py` - pulls name, emails, phones, socials, address, description, founded year, services, and industry
- `techstack.py` - checks HTML and headers for common tech signatures and grabs focus areas from `<h2>` tags
- `output.py` - reads, merges, and writes JSON/CSV files
- `log.py` - logs `INFO` to console and `DEBUG` to `scraper.log`
- `web.py`, `static/index.html` - local browser UI that runs `main.py` and streams logs
- `tests/` - offline unit and integration tests

## Output Fields

`name`, `website`, `emails`, `phones`, `linkedin`, `twitter`, `address`, `description`, `founded`, `services`, `industry`, `tech_stack`, `focus_areas`, `sources`, `status`

List fields stay lists in JSON and get joined with `"; "` in CSV. Missing fields stay empty (`""` or `[]`).

## Setup

```bash
pip install -r requirements.txt
```

## Usage

### CLI

```bash
# Seed URLs
python3 main.py --urls https://example.com https://python.org

# Company names (uses Wikidata/Wikipedia)
python3 main.py --names Freshworks PayPal

# DuckDuckGo search
python3 main.py --query "cloud startups in Europe" --limit 5

# URLs from a file (one per line, # comments skipped)
python3 main.py --file urls.txt --delay 2.0

# Merge into existing output instead of overwriting
python3 main.py --names Freshworks --append
```

| Flag | Default | Description |
|------|---------|-------------|
| `--query TEXT` | none | Search query |
| `--urls URL...` | none | One or more seed URLs |
| `--names NAME...` | none | One or more company names |
| `--file FILE` | none | File with one URL per line |
| `--limit N` | `10` | Max search results for `--query` |
| `--out DIR` | `output` | Output directory |
| `--delay SEC` | `1.0` | Seconds to wait between requests |
| `--append` | off | Merge with existing output |

Pass one of `--query`, `--urls`, `--names`, or `--file`.

### Web UI

```bash
python3 web.py
```

Open `http://127.0.0.1:8000` to run scrapes, watch live logs, view results in a table, and download CSV or JSON.

## Output

Runs write `output/companies.json` and `output/companies.csv` by default (`output/` is gitignored). Use `--append` to merge new rows by website or name.

Example output lives in [`sample_output/`](sample_output/).

## Tests

```bash
pytest -q
```

## Notes

- Uses `requests` and BeautifulSoup (`html.parser`), so JS-heavy sites may log a warning and return partial data.
- No API keys needed.
- DuckDuckGo sometimes rate-limits search requests, so `--urls` and `--names` are more reliable.
- `robots.txt` is not enforced.
