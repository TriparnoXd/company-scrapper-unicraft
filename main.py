import argparse
import os
import time
from urllib.parse import urljoin, urlparse
from bs4 import BeautifulSoup

import extract
import fetch
import output
import search
import sources
import techstack
import validate
from log import get_logger

logger = get_logger()

CONTENT_FIELDS = [
    "emails", "phones", "linkedin", "twitter", "address", "description",
    "founded", "services", "industry", "tech_stack", "focus_areas",
]


def empty_record(url, status):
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


def pick_pages(soup, base_url):
    domain = urlparse(base_url).netloc
    base = base_url.rstrip("/")
    links = []

    for a in soup.find_all("a", href=True):
        url = urljoin(base_url, a["href"]).split("#")[0].rstrip("/")
        p = urlparse(url)
        if p.netloc != domain or url == base or url in links:
            continue
        if "about" in p.path.lower() or "contact" in p.path.lower():
            links.append(url)
        if len(links) >= 2:
            break

    return links


def process_url(url, delay):
    soup, headers, error = fetch.get(url, delay=delay)
    if error:
        logger.warning("Skipping %s: %s", url, error)
        return empty_record(url, status=f"error: {error}")

    extra_pages = pick_pages(soup, url)
    combined_html = str(soup)
    for page_url in extra_pages:
        extra_soup, _, _ = fetch.get(page_url, delay=delay)
        if extra_soup:
            combined_html += " " + str(extra_soup)

    basic = extract.extract_basic(soup, url)
    medium = extract.extract_medium(soup, url)
    if extra_pages:
        merged = BeautifulSoup(combined_html, "html.parser")
        basic["emails"] = extract.get_emails(merged)
        basic["phones"] = extract.get_phones(merged)
        medium["address"] = extract.get_address(merged) or medium["address"]

    rec = {**basic, **medium}
    rec["tech_stack"] = techstack.detect_tech(combined_html, headers)
    rec["focus_areas"] = techstack.get_focus_areas(soup)

    has_info = rec["emails"] or rec["phones"] or rec["description"] or rec["linkedin"] or rec["twitter"]
    rec["status"] = "ok" if has_info else "partial"
    return rec


def merge_record(base, overlay, source):
    for key, val in overlay.items():
        if not val:
            continue
        if not base.get(key):
            base[key] = val
        if source not in base.setdefault("sources", []):
            base["sources"].append(source)
    return base


def process_company(name, website=None, delay=1.0):
    rec = empty_record(website or "", status="pending")
    rec["name"] = name

    if website:
        try:
            scraped = process_url(website, delay=delay)
            content = {k: scraped.get(k) for k in CONTENT_FIELDS}
            if any(content.values()):
                merge_record(rec, content, "official")
            if scraped.get("status") == "ok":
                rec["status"] = "ok"
                return rec
        except Exception as e:
            logger.warning("Official site failed for %s: %s", name, e)

    try:
        wd = sources.wikidata(name)
        if wd:
            merge_record(rec, wd, "wikidata")
    except Exception as e:
        logger.warning("Wikidata failed for %s: %s", name, e)

    try:
        wp = sources.wikipedia(name)
        if wp.get("description") and not rec.get("description"):
            merge_record(rec, wp, "wikipedia")
    except Exception as e:
        logger.warning("Wikipedia failed for %s: %s", name, e)

    rec["status"] = "ok" if any(rec.get(f) for f in CONTENT_FIELDS) else "error: no data"
    return rec


def parse_args():
    parser = argparse.ArgumentParser(description="Discover and scrape company info from the web.")
    group = parser.add_mutually_exclusive_group(required=True)
    group.add_argument("--query", metavar="TEXT", help="Search query string")
    group.add_argument("--urls", nargs="+", metavar="URL", help="One or more seed URLs")
    group.add_argument("--names", nargs="+", metavar="NAME", help="One or more company names")
    group.add_argument("--file", metavar="FILE", help="File with one URL per line")
    parser.add_argument("--limit", type=int, default=10, metavar="N", help="Max search results (default: 10)")
    parser.add_argument("--out", default="output", metavar="DIR", help="Output directory (default: output)")
    parser.add_argument("--append", action="store_true", help="Merge into existing output instead of overwriting")
    parser.add_argument("--delay", type=float, default=1.0, metavar="SEC", help="Delay between requests (default: 1.0)")
    return parser.parse_args()


def load_urls_from_file(path):
    with open(path, "r", encoding="utf-8") as f:
        return [line.strip() for line in f if line.strip() and not line.startswith("#")]


def main():
    args = parse_args()
    records = []
    rejected_count = 0

    if args.names:
        for i, name in enumerate(args.names):
            if i > 0:
                time.sleep(args.delay)
            records.append(process_company(name, delay=args.delay))
    else:
        if args.query:
            raw_urls = search.search_companies(args.query, limit=args.limit)
        elif args.file:
            raw_urls = load_urls_from_file(args.file)
        else:
            raw_urls = args.urls

        valid_urls, rejected = validate.clean_urls(raw_urls)
        rejected_count = len(rejected)
        logger.info("Processing %d URLs (%d rejected)", len(valid_urls), rejected_count)

        for url in valid_urls:
            try:
                records.append(process_url(url, args.delay))
            except Exception as e:
                logger.error("Unexpected error for %s: %s", url, e)
                records.append(empty_record(url, status=f"error: {e}"))

    json_path = os.path.join(args.out, "companies.json")
    csv_path = os.path.join(args.out, "companies.csv")
    if args.append:
        records = output.merge_dedupe(output.load_json(json_path), records)

    output.write_json(records, json_path)
    output.write_csv(records, csv_path)

    ok = sum(1 for r in records if r["status"] == "ok")
    print("\n--- Summary ---")
    print(f"Processed : {len(records)}")
    print(f"Succeeded : {ok}")
    print(f"Failed    : {len(records) - ok}")
    print(f"Rejected  : {rejected_count}")
    print(f"Output    : {json_path}, {csv_path}")


if __name__ == "__main__":
    main()
