"""CLI entry point and main orchestration for the company scraper."""

import argparse
import os
import sys
import time

import fetch
import validate
import search
import extract
import techstack
import output
import sources
from log import get_logger

logger = get_logger()


def empty_record(url: str, status: str) -> dict:
    """Return a fully-keyed record dict with empty defaults."""
    return {
        "name": "",
        "website": url,
        "emails": [],
        "phones": [],
        "linkedin": "",
        "twitter": "",
        "address": "",
        "description": "",
        "founded": "",
        "services": [],
        "industry": "",
        "tech_stack": [],
        "focus_areas": [],
        "sources": [],
        "status": status,
    }


def pick_pages(soup, base_url: str) -> list[str]:
    """Return up to 2 same-domain about/contact page links from the homepage."""
    from urllib.parse import urlparse, urljoin

    base_domain = urlparse(base_url).netloc
    found: list[str] = []
    seen: set[str] = set()

    for anchor in soup.find_all("a", href=True):
        href: str = anchor["href"]
        full_url = urljoin(base_url, href)
        parsed = urlparse(full_url)
        if parsed.netloc != base_domain:
            continue
        path_lower = parsed.path.lower()
        if any(keyword in path_lower for keyword in ("about", "contact")):
            normalized = full_url.split("#")[0].rstrip("/")
            if normalized not in seen and normalized != base_url.rstrip("/"):
                seen.add(normalized)
                found.append(normalized)
        if len(found) >= 2:
            break
    return found


def process_url(url: str, delay: float) -> dict:
    """Fetch a URL and extract all available company data."""
    soup, headers, error = fetch.get(url, delay=delay)
    if error:
        logger.warning("Skipping %s — %s", url, error)
        return empty_record(url, status=f"error: {error}")

    extra_pages = pick_pages(soup, url)
    combined_text = soup.get_text()
    combined_html = str(soup)

    for page_url in extra_pages:
        extra_soup, _, extra_error = fetch.get(page_url, delay=delay)
        if extra_soup:
            combined_text += " " + extra_soup.get_text()
            combined_html += " " + str(extra_soup)

    basic = extract.extract_basic(soup, url)
    medium = extract.extract_medium(soup, url)

    if extra_pages:
        from bs4 import BeautifulSoup
        merged_soup = BeautifulSoup(combined_html, "html.parser")
        basic["emails"] = extract.get_emails(merged_soup)
        basic["phones"] = extract.get_phones(merged_soup)
        medium["address"] = extract.get_address(merged_soup) or medium["address"]

    record = {**basic, **medium}
    record["tech_stack"] = techstack.detect_tech(combined_html, headers)
    record["focus_areas"] = techstack.get_focus_areas(soup)

    # Mark sparse records so callers know the extraction was thin
    has_contact = bool(record.get("emails") or record.get("phones"))
    has_info = bool(
        record.get("description") or record.get("linkedin") or record.get("twitter")
    )
    record["status"] = "ok" if (has_contact or has_info) else "partial"
    return record


# Fields that represent genuinely extracted content — used to decide whether
# a record should be merged/tagged as a source and whether it counts as "ok".
CONTENT_FIELDS = [
    "emails", "phones", "linkedin", "twitter", "address", "description",
    "founded", "services", "industry", "tech_stack", "focus_areas",
]


def merge_record(base: dict, overlay: dict, source_label: str) -> dict:
    """Fill empty base fields from overlay and tag the source used."""
    for key, value in overlay.items():
        if value not in (None, "", []):
            if not base.get(key):
                base[key] = value
            base.setdefault("sources", [])
            if source_label not in base["sources"]:
                base["sources"].append(source_label)
    return base


def process_company(name: str, website: str = None, delay: float = 1.0) -> dict:
    """Extract company data: official site first, then Wikidata, then Wikipedia."""
    record = empty_record(website or "", status="pending")
    record["name"] = name

    # 1. Official website
    if website:
        try:
            rec = process_url(website, delay=delay)
            content = {key: rec.get(key) for key in CONTENT_FIELDS}
            if any(value not in (None, "", []) for value in content.values()):
                record = merge_record(record, content, "official")
            if rec.get("status") == "ok":
                record["status"] = "ok"
                return record
        except Exception as error:
            logger.warning("Official site failed for %s: %s", name, error)

    # 2. Wikidata fallback
    try:
        wd = sources.wikidata(name)
        if wd:
            record = merge_record(record, wd, "wikidata")
    except Exception as error:
        logger.warning("Wikidata failed for %s: %s", name, error)

    # 3. Wikipedia fallback
    try:
        wp = sources.wikipedia(name)
        if wp.get("description") and not record.get("description"):
            record = merge_record(record, wp, "wikipedia")
    except Exception as error:
        logger.warning("Wikipedia failed for %s: %s", name, error)

    has_content = any(record.get(field) for field in CONTENT_FIELDS)
    record["status"] = "ok" if has_content else "error: no data"
    return record


def parse_args() -> argparse.Namespace:
    """Parse and return CLI arguments."""
    parser = argparse.ArgumentParser(
        description="Company Discovery Web Scraper — extract company info from the web."
    )
    group = parser.add_mutually_exclusive_group(required=True)
    group.add_argument("--query", metavar="TEXT", help="Search query string")
    group.add_argument(
        "--urls", nargs="+", metavar="URL", help="One or more seed URLs"
    )
    group.add_argument(
        "--names", nargs="+", metavar="NAME", help="One or more company names"
    )
    group.add_argument(
        "--file", metavar="FILE", help="Path to a file with one URL per line"
    )
    parser.add_argument(
        "--limit", type=int, default=10,
        metavar="N", help="Max companies from search (default: 10)"
    )
    parser.add_argument(
        "--out", default="output",
        metavar="DIR", help="Output directory (default: output)"
    )
    parser.add_argument(
        "--append", action="store_true",
        help="Merge results into existing output instead of overwriting"
    )
    parser.add_argument(
        "--delay", type=float, default=1.0,
        metavar="SECONDS", help="Delay between requests in seconds (default: 1.0)"
    )
    return parser.parse_args()


def load_urls_from_file(filepath: str) -> list[str]:
    """Read one URL per line from a file, skipping blanks and comments."""
    with open(filepath, "r", encoding="utf-8") as file_handle:
        return [
            line.strip()
            for line in file_handle
            if line.strip() and not line.startswith("#")
        ]


def main() -> None:
    """Run the scraper end-to-end based on CLI arguments."""
    args = parse_args()

    records: list[dict] = []
    rejected = 0

    if args.names:
        for i, name in enumerate(args.names):
            if i > 0:
                time.sleep(args.delay)
            records.append(process_company(name, delay=args.delay))
    elif args.query:
        raw_urls = search.search_companies(args.query, limit=args.limit)
        valid_urls, rejected = validate.clean_urls(raw_urls)
        logger.info("Processing %d URLs (%d rejected)", len(valid_urls), rejected)
        for url in valid_urls:
            try:
                records.append(process_url(url, args.delay))
            except Exception as exc:
                logger.error("Unexpected error for %s: %s", url, exc)
                records.append(empty_record(url, status=f"error: {exc}"))
    elif args.file:
        raw_urls = load_urls_from_file(args.file)
        valid_urls, rejected = validate.clean_urls(raw_urls)
        logger.info("Processing %d URLs (%d rejected)", len(valid_urls), rejected)
        for url in valid_urls:
            try:
                records.append(process_url(url, args.delay))
            except Exception as exc:
                logger.error("Unexpected error for %s: %s", url, exc)
                records.append(empty_record(url, status=f"error: {exc}"))
    else:
        valid_urls, rejected = validate.clean_urls(args.urls)
        logger.info("Processing %d URLs (%d rejected)", len(valid_urls), rejected)
        for url in valid_urls:
            try:
                records.append(process_url(url, args.delay))
            except Exception as exc:
                logger.error("Unexpected error for %s: %s", url, exc)
                records.append(empty_record(url, status=f"error: {exc}"))

    json_path = os.path.join(args.out, "companies.json")
    csv_path = os.path.join(args.out, "companies.csv")

    if args.append:
        existing = output.load_json(json_path)
        records = output.merge_dedupe(existing, records)

    output.write_json(records, json_path)
    output.write_csv(records, csv_path)

    succeeded = sum(1 for r in records if r["status"] == "ok")
    failed = len(records) - succeeded
    print(f"\n--- Summary ---")
    print(f"Processed : {len(records)}")
    print(f"Succeeded : {succeeded}")
    print(f"Failed    : {failed}")
    print(f"Rejected  : {rejected}")
    print(f"Output    : {json_path}, {csv_path}")


if __name__ == "__main__":
    main()
