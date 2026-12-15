#!/usr/bin/env python3
"""Pull the long-tail out of Google Search Console, with the filters applied.

Step one of the AI query mining method: take the queries a site already ranks
for at 5, 7, 8 or 10+ words, question-shaped or comparison-shaped, then keep
only the ones worth fixing on a page that already exists.

Two ways in:

  * a Search Console Performance export (CSV), filtered locally
  * the Search Analytics API, filtered server-side with an RE2 regex

Nothing here is invented. Every row is a query Search Console returned, with
its own impressions, clicks, CTR and position. A query appearing in the long
tail is a fact about the site's search traffic, not proof that Google showed an
AI Overview or an AI Mode answer for it. That part is checked by hand.

Usage:
  python3 scripts/gsc_longtail.py --from-csv export.csv --filter words7 \
      --out longtail.csv
  GSC_ACCESS_TOKEN=... python3 scripts/gsc_longtail.py --site https://example.com/ \
      --days 180 --filter words7 --with-page --tracker-out tracker.csv

Exit codes: 0 ok, 2 bad usage or missing credentials, 3 API error.
"""

import argparse
import csv
import datetime
import json
import os
import re
import sys
import urllib.error
import urllib.parse
import urllib.request

API_ROOT = "https://www.googleapis.com/webmasters/v3/sites"
API_ROW_LIMIT = 25000

# The word-count filters from the method. Each one is an RE2 expression that
# matches a query of at least N words.
WORD_FILTERS = {
    5: r"^(\S+\s+){4,}\S+$",
    7: r"^(\S+\s+){6,}\S+$",
    8: r"^(\S+\s+){7,}\S+$",
    10: r"^(\S+\s+){9,}\S+$",
}
QUESTION_FILTER = r"(?i)^(how|what|why|when|where|which|can|does|is|should)\b"
COMPARISON_FILTER = r"(?i)\b(vs|versus|difference|compare|better|alternative)\b"

PRESETS = {
    "words5": WORD_FILTERS[5],
    "words7": WORD_FILTERS[7],
    "words8": WORD_FILTERS[8],
    "words10": WORD_FILTERS[10],
    "question": QUESTION_FILTER,
    "comparison": COMPARISON_FILTER,
}

TRACKER_COLUMNS = [
    "Query",
    "Word Count",
    "Ranking URL",
    "Impressions",
    "Clicks",
    "CTR",
    "Position",
    "AIO Presence",
    "Content Gap",
    "Proposed Change",
    "Implementation Date",
    "AI Impressions Before",
    "AI Impressions After",
    "AI Clicks Before",
    "AI Clicks After",
]

LONGTAIL_COLUMNS = [
    "Query",
    "Word Count",
    "Ranking URL",
    "Impressions",
    "Clicks",
    "CTR",
    "Position",
]

# The per-page brief: one row per page worth fixing, ranked, with the two
# columns a person has to write (the gap and the change) left empty.
BRIEF_COLUMNS = [
    "Page",
    "Queries",
    "Impressions",
    "Clicks",
    "CTR",
    "Position",
    "Content Gap",
    "Proposed Change",
    "Implementation Date",
]


# --------------------------------------------------------------------------
# filters
# --------------------------------------------------------------------------


def resolve_filters(specs):
    """Turn filter names (words7, question, ...) or raw regexes into patterns."""
    patterns = []
    for spec in specs:
        expression = PRESETS.get(spec.strip().lower(), spec)
        patterns.append(re.compile(expression))
    return patterns


def word_count(query):
    return len(query.split())


def matches(query, patterns, match_any=False):
    if not patterns:
        return True
    hits = [bool(p.search(query)) for p in patterns]
    return any(hits) if match_any else all(hits)


# --------------------------------------------------------------------------
# rows
# --------------------------------------------------------------------------


class Row(object):
    """One query, with the numbers Search Console reported for it."""

    def __init__(self, query, impressions, clicks, ctr, position, page=""):
        self.query = query
        self.impressions = float(impressions)
        self.clicks = float(clicks)
        self.ctr = float(ctr)  # percent, e.g. 0.87 means 0.87%
        self.position = float(position)
        self.page = page or ""

    @property
    def words(self):
        return word_count(self.query)

    def as_longtail(self):
        return [
            self.query,
            str(self.words),
            self.page,
            "%d" % round(self.impressions),
            "%d" % round(self.clicks),
            "%.2f%%" % self.ctr,
            "%.1f" % self.position,
        ]

    def as_tracker(self, ai_before=None, ai_after=None):
        ai_before = ai_before or (None, None)
        ai_after = ai_after or (None, None)
        row = self.as_longtail() + [""] * (len(TRACKER_COLUMNS) - len(LONGTAIL_COLUMNS))
        if ai_before[0] is not None:
            row[11] = "%d" % ai_before[0]
            row[13] = "%d" % ai_before[1]
        if ai_after[0] is not None:
            row[12] = "%d" % ai_after[0]
            row[14] = "%d" % ai_after[1]
        return row


def parse_ctr(value):
    """CTR arrives as '3.36%' from the UI export and 0.0336 from the API."""
    text = str(value).strip().replace(",", "")
    if not text:
        return 0.0
    if text.endswith("%"):
        return float(text[:-1])
    number = float(text)
    if number <= 1.0:
        return number * 100.0
    return number


def parse_number(value):
    return float(str(value).strip().replace(",", ""))


def read_export(path):
    """Read a Search Console Performance export (queries sheet, CSV)."""
    with open(path, "r", encoding="utf-8-sig", newline="") as handle:
        reader = csv.DictReader(handle)
        if reader.fieldnames is None:
            raise SystemExit("%s has no header row" % path)
        lookup = {}
        for name in reader.fieldnames:
            lookup[name.strip().lower()] = name
        try:
            query_key = next(
                lookup[k]
                for k in ("query", "top queries", "queries", "search query")
                if k in lookup
            )
        except StopIteration:
            raise SystemExit(
                "%s has no query column (looked for 'Query', 'Top queries', "
                "'Queries'). Columns found: %s"
                % (path, ", ".join(reader.fieldnames))
            )
        rows = []
        for raw in reader:
            query = (raw.get(query_key) or "").strip()
            if not query:
                continue
            try:
                rows.append(
                    Row(
                        query,
                        parse_number(raw.get(lookup.get("impressions", ""), 0) or 0),
                        parse_number(raw.get(lookup.get("clicks", ""), 0) or 0),
                        parse_ctr(raw.get(lookup.get("ctr", ""), 0) or 0),
                        parse_number(raw.get(lookup.get("position", ""), 0) or 0),
                    )
                )
            except ValueError:
                continue  # a footer or a total line
        return rows


# --------------------------------------------------------------------------
# API
# --------------------------------------------------------------------------


def _post(site, token, body):
    url = "%s/%s/searchAnalytics/query" % (
        API_ROOT,
        urllib.parse.quote(site, safe=""),
    )
    request = urllib.request.Request(
        url,
        data=json.dumps(body).encode("utf-8"),
        headers={
            "Authorization": "Bearer " + token,
            "Content-Type": "application/json",
        },
    )
    try:
        with urllib.request.urlopen(request, timeout=60) as response:
            return json.load(response)
    except urllib.error.HTTPError as error:
        detail = error.read().decode("utf-8", "replace")[:600]
        raise SystemExit(
            "Search Console API returned HTTP %s for %s: %s"
            % (error.code, site, detail)
        )
    except urllib.error.URLError as error:
        raise SystemExit("could not reach the Search Console API: %s" % error)


def api_rows(site, token, start_date, end_date, dimensions, regex=None, scope=None):
    """Every row the API will give us for this window, paged in 25k chunks."""
    rows = []
    start_row = 0
    while True:
        body = {
            "startDate": start_date,
            "endDate": end_date,
            "dimensions": dimensions,
            "rowLimit": API_ROW_LIMIT,
            "startRow": start_row,
        }
        if scope:
            body["scope"] = scope
            body["type"] = "web"
        if regex:
            body["dimensionFilterGroups"] = [
                {
                    "groupType": "and",
                    "filters": [
                        {
                            "dimension": "query",
                            "operator": "includingRegex",
                            "expression": regex,
                        }
                    ],
                }
            ]
        payload = _post(site, token, body)
        chunk = payload.get("rows") or []
        rows.extend(chunk)
        if len(chunk) < API_ROW_LIMIT:
            return rows
        start_row += API_ROW_LIMIT


def normalise_url(url):
    text = (url or "").strip().lower()
    for scheme in ("https://", "http://"):
        if text.startswith(scheme):
            text = text[len(scheme):]
    if text.startswith("www."):
        text = text[4:]
    return text.rstrip("/")


def page_ai_metrics(site, token, start_date, end_date):
    """Generative AI impressions and clicks per page for one window.

    The generative AI scope has no query dimension and no average position, so
    this is the only per-page view of AI performance the API offers.
    """
    rows = api_rows(
        site,
        token,
        start_date,
        end_date,
        ["page"],
        regex=None,
        scope="generativeAi",
    )
    metrics = {}
    for row in rows:
        keys = row.get("keys") or []
        if not keys:
            continue
        metrics[normalise_url(keys[0])] = (
            int(round(row.get("impressions", 0))),
            int(round(row.get("clicks", 0))),
        )
    return metrics


def top_pages(site, token, start_date, end_date, regex):
    """Best page per query, by clicks then impressions."""
    rows = api_rows(
        site, token, start_date, end_date, ["query", "page"], regex=regex
    )
    best = {}
    for row in rows:
        keys = row.get("keys") or []
        if len(keys) < 2:
            continue
        query, page = keys[0], keys[1]
        rank = (row.get("clicks", 0), row.get("impressions", 0))
        if query not in best or rank > best[query][0]:
            best[query] = (rank, page)
    return {query: value[1] for query, value in best.items()}


def api_candidates(site, token, start_date, end_date, patterns, match_any):
    """Query-level rows, filtered server-side by one regex where possible.

    AND mode sends the first filter to the API, which returns a superset, then
    filters the rest locally. OR mode has to run one request per filter,
    because a single server-side regex would drop the other branches.
    """
    collected = {}
    if match_any and len(patterns) > 1:
        for pattern in patterns:
            for row in api_rows(
                site, token, start_date, end_date, ["query"], regex=pattern.pattern
            ):
                keys = row.get("keys") or []
                if keys:
                    collected[keys[0]] = row
    else:
        regex = patterns[0].pattern if patterns else None
        for row in api_rows(site, token, start_date, end_date, ["query"], regex=regex):
            keys = row.get("keys") or []
            if keys:
                collected[keys[0]] = row
    rows = []
    for query, row in collected.items():
        rows.append(
            Row(
                query,
                row.get("impressions", 0),
                row.get("clicks", 0),
                parse_ctr(row.get("ctr", 0)),
                row.get("position", 0),
            )
        )
    return rows


# --------------------------------------------------------------------------
# selection and output
# --------------------------------------------------------------------------


def select(rows, patterns, args):
    """Keep the rows that clear the regexes and the prioritisation thresholds."""
    kept = []
    brands = [b.strip().lower() for b in args.brand if b.strip()]
    for row in rows:
        if row.position <= 0:
            continue
        if row.impressions < args.min_impressions:
            continue
        if not (args.position_min <= row.position <= args.position_max):
            continue
        if row.ctr > args.max_ctr:
            continue
        if not matches(row.query, patterns, args.any_filter):
            continue
        lowered = row.query.lower()
        if any(brand in lowered for brand in brands):
            continue
        kept.append(row)
    kept.sort(key=lambda r: (-r.impressions, r.position))
    if args.top:
        kept = kept[: args.top]
    return kept


def page_briefs(rows):
    """Group the shortlist by the page that ranks for it, ranked by impressions.

    This is the artefact the sprint actually works from: one row per page, the
    queries it should answer, and the two fields only a person can fill.
    """
    groups = {}
    for row in rows:
        groups.setdefault(row.page or "(page not attributed)", []).append(row)
    briefs = []
    for page, items in groups.items():
        impressions = sum(item.impressions for item in items)
        clicks = sum(item.clicks for item in items)
        ctr = (clicks / impressions * 100.0) if impressions else 0.0
        position = sum(item.position for item in items) / len(items)
        briefs.append(
            [
                page,
                str(len(items)),
                "%d" % round(impressions),
                "%d" % round(clicks),
                "%.2f%%" % ctr,
                "%.1f" % position,
                "",
                "",
                "",
            ]
        )
    briefs.sort(key=lambda brief: (-int(brief[2]), brief[0]))
    return briefs


def write_csv(path, header, rows):
    with open(path, "w", encoding="utf-8", newline="") as handle:
        writer = csv.writer(handle)
        writer.writerow(header)
        writer.writerows(rows)


def date_window(args):
    if args.start_date or args.end_date:
        if not (args.start_date and args.end_date):
            raise SystemExit("pass both --start-date and --end-date")
        return args.start_date, args.end_date
    today = datetime.date.today()
    return (
        (today - datetime.timedelta(days=args.days)).isoformat(),
        today.isoformat(),
    )


def parse_range(text, default):
    if not text:
        return default
    try:
        low, high = text.split(":")
        return float(low), float(high)
    except ValueError:
        raise SystemExit("--position wants two numbers, like 4:20")


def parse_date_range(text):
    try:
        start, end = text.split(":")
    except ValueError:
        raise SystemExit("expected YYYY-MM-DD:YYYY-MM-DD, got %r" % text)
    return start.strip(), end.strip()


def build_parser():
    parser = argparse.ArgumentParser(
        description="Pull long-tail queries out of Google Search Console with "
        "the AI query mining filters applied.",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="Filters: words5, words7, words8, words10, question, comparison, "
        "or any RE2 expression. Repeat --filter to combine them.",
    )
    source = parser.add_argument_group("source")
    source.add_argument("--from-csv", metavar="FILE", help="Search Console Performance export (CSV)")
    source.add_argument("--site", help="Search Console property, e.g. https://example.com/")
    source.add_argument("--access-token", default=os.environ.get("GSC_ACCESS_TOKEN", ""),
                        help="OAuth access token (or set GSC_ACCESS_TOKEN)")
    source.add_argument("--days", type=int, default=180, help="window length in days (default 180)")
    source.add_argument("--start-date", help="YYYY-MM-DD, overrides --days")
    source.add_argument("--end-date", help="YYYY-MM-DD, overrides --days")

    filters = parser.add_argument_group("filters")
    filters.add_argument("--filter", action="append", default=None,
                         help="words7, words8, question, comparison or a regex (default words7)")
    filters.add_argument("--any-filter", action="store_true",
                         help="match any filter instead of all of them")
    filters.add_argument("--min-impressions", type=float, default=10.0)
    filters.add_argument("--position", default="4:20", metavar="MIN:MAX")
    filters.add_argument("--max-ctr", type=float, default=1.0, help="percent, default 1")
    filters.add_argument("--brand", action="append", default=[],
                         help="brand or variant to exclude, repeatable or comma-separated")

    extra = parser.add_argument_group("extra columns")
    extra.add_argument("--with-page", action="store_true",
                       help="attribute each query to its best-ranking page (API only)")
    extra.add_argument("--ai-before", metavar="START:END",
                       help="generative AI window to record as 'before' (API only, needs --with-page)")
    extra.add_argument("--ai-after", metavar="START:END",
                       help="generative AI window to record as 'after'")

    out = parser.add_argument_group("output")
    out.add_argument("--out", metavar="FILE", help="write the long-tail table here")
    out.add_argument("--tracker-out", metavar="FILE",
                     help="write the 15-column master tracker here")
    out.add_argument("--brief-out", metavar="FILE",
                     help="write the per-page brief here, one ranked row per page (API only)")
    out.add_argument("--top", type=int, default=0, help="keep only the top N rows by impressions")
    out.add_argument("--quiet", action="store_true")
    return parser


def main(argv=None):
    parser = build_parser()
    args = parser.parse_args(argv)
    args.position_min, args.position_max = parse_range(args.position, (4.0, 20.0))
    brands = []
    for item in args.brand:
        brands.extend(item.split(","))
    args.brand = brands

    specs = args.filter or ["words7"]
    patterns = resolve_filters(specs)
    match_any = args.any_filter

    if args.from_csv:
        if args.with_page or args.ai_before or args.ai_after or args.brief_out:
            raise SystemExit(
                "--with-page, --brief-out and the AI windows need the API; a CSV "
                "export has no page column"
            )
        rows = read_export(args.from_csv)
        source_label = args.from_csv
    elif args.site:
        if not args.access_token:
            raise SystemExit(
                "the API needs a token: pass --access-token or set GSC_ACCESS_TOKEN.\n"
                "Any OAuth client with the webmasters.readonly scope works; "
                "gcloud auth application-default print-access-token is the shortest path."
            )
        start_date, end_date = date_window(args)
        rows = api_candidates(args.site, args.access_token, start_date, end_date, patterns, match_any)
        source_label = "%s (%s to %s)" % (args.site, start_date, end_date)
        if args.with_page:
            pages = top_pages(
                args.site,
                args.access_token,
                start_date,
                end_date,
                patterns[0].pattern if patterns else None,
            )
            for row in rows:
                row.page = pages.get(row.query, "")
    else:
        parser.error("give me either --from-csv FILE or --site PROPERTY")

    kept = select(rows, patterns, args)

    ai_before_metrics = {}
    ai_after_metrics = {}
    if args.ai_before or args.ai_after:
        if not args.with_page:
            raise SystemExit("the AI windows are recorded per page, so add --with-page")
        if args.ai_before:
            start, end = parse_date_range(args.ai_before)
            ai_before_metrics = page_ai_metrics(args.site, args.access_token, start, end)
        if args.ai_after:
            start, end = parse_date_range(args.ai_after)
            ai_after_metrics = page_ai_metrics(args.site, args.access_token, start, end)

    tracker_rows = []
    for row in kept:
        key = normalise_url(row.page) if row.page else None
        tracker_rows.append(
            row.as_tracker(
                ai_before_metrics.get(key) if key else None,
                ai_after_metrics.get(key) if key else None,
            )
        )

    if args.out:
        write_csv(args.out, LONGTAIL_COLUMNS, [row.as_longtail() for row in kept])
    if args.tracker_out:
        write_csv(args.tracker_out, TRACKER_COLUMNS, tracker_rows)
    if args.brief_out:
        write_csv(args.brief_out, BRIEF_COLUMNS, page_briefs(kept))

    if not args.quiet:
        print("source: %s" % source_label)
        print("filters: %s (%s)" % (", ".join(specs), "any" if match_any else "all"))
        print("thresholds: impressions >= %g, position %g-%g, CTR <= %g%%"
              % (args.min_impressions, args.position_min, args.position_max, args.max_ctr))
        print("queries returned: %d" % len(rows))
        print("after the thresholds: %d" % len(kept))
        if args.out:
            print("wrote %s" % args.out)
        if args.tracker_out:
            print("wrote %s" % args.tracker_out)
        if args.brief_out:
            print("wrote %s" % args.brief_out)
        if not kept:
            print("nothing cleared the thresholds: widen the window, lower "
                  "--min-impressions, or start at a shorter word count")
    return 0


if __name__ == "__main__":
    sys.exit(main())
