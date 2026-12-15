# ai-query-mining

An agent skill for mining Google Search Console for the long-tail queries a site
already ranks for but does not answer, and turning the shortlist into edits on
existing pages.

The idea is not new and it is easy to state badly. Google's AI features break a
complex question into several related searches before answering, so the win is
making one existing page a good source for a cluster of related questions rather
than publishing a new post per keyword. The site already ranks for those
questions, which is why they are in Search Console at all. What is missing is the
answer.

```bash
python3 scripts/gsc_longtail.py --from-csv queries.csv --filter words7 \
  --brand "brand name" --out longtail.csv
```

```
source: queries.csv
filters: words7 (all)
thresholds: impressions >= 10, position 4-20, CTR <= 1%
queries returned: 18
after the thresholds: 10
```

## Install

No dependencies. Python 3.10 or newer.

```bash
git clone https://github.com/shubhamgrover/ai-query-mining
cd ai-query-mining
python3 scripts/gsc_longtail.py --help
```

As an agent skill:

```bash
npx skills add shubhamgrover/ai-query-mining
```

## The method, step by step

| Step | What you do | Where it lives |
| :--- | :--- | :--- |
| 1. Extract | Last six months of queries, filtered with a word-count, question or comparison regex | `SKILL.md`, `references/regex-filters.md`, the script |
| 2. Prioritise | Impressions 10+, position 4 to 20, CTR under 1%, non-branded, relevant, existing ranking URL, AI Overview checked by hand | `references/thresholds.md` |
| 3. Cluster | By intent, then by the URL that already ranks. One cluster, one page | `SKILL.md` |
| 4. Validate | Run each query in Google, record whether an AI Overview or AI Mode answer appears | `SKILL.md`, the `AIO Presence` column |
| 5. Fix | Direct answer, comparison table, expert insight, original diagram, worked example, checklist, internal links. On the page that exists | `SKILL.md` |
| 6. Track | Weekly: extract, cluster, validate, find the gap, optimise 5 to 10 pages, record AI impressions and clicks | `templates/master-tracker.csv` |
| 7. Evaluate | Monthly, against pages you deliberately left untouched | `SKILL.md` |

## The script

Two ways in, same filters out. `scripts/gsc_longtail.py` is step one and step
two, so the weekly extract is one command instead of a manual export and a
pivot table.

One run produces the ranked shortlist, the tracker and the per-page brief:

```bash
python3 scripts/gsc_longtail.py --site https://example.com/ --days 180 \
  --filter words7 --with-page \
  --tracker-out tracker.csv --brief-out brief.csv
```

| File | What is in it |
| :--- | :--- |
| `tracker.csv` | One row per query that cleared the thresholds, ranked by impressions. The seven Search Console columns are filled, the eight judgement columns are empty |
| `brief.csv` | The same rows collapsed into pages, ranked by total impressions, with the count of queries behind each one. This is the list you work through |
| `--out` file, if you ask for it | The bare long-tail table, seven columns, for a pivot table or a client sheet |

**From an export.** Download Performance, Search results, Queries as CSV and
point the script at it:

```bash
python3 scripts/gsc_longtail.py --from-csv queries.csv \
  --filter words7 --min-impressions 10 --position 4:20 --max-ctr 1 \
  --brand "brand name" --out longtail.csv
```

**From the API.** Filters go to Google as an RE2 regex, so the API returns the
long tail rather than the top 25,000 queries:

```bash
export GSC_ACCESS_TOKEN="$(gcloud auth application-default print-access-token)"
python3 scripts/gsc_longtail.py --site https://example.com/ --days 180 \
  --filter words7 --with-page --tracker-out tracker.csv
```

Any OAuth client with the `webmasters.readonly` scope works. `--with-page` adds a
second pass grouped by query and page, and attributes each query to the page with
the most clicks for it, which is the URL you will edit.

**Generative AI columns.** Search Console's generative AI data has no query
dimension, so AI impressions and clicks can only be recorded per page. Pass two
windows and the tracker's four AI columns fill from the page each query ranks
with:

```bash
python3 scripts/gsc_longtail.py --site https://example.com/ --days 30 \
  --filter words7 --with-page \
  --ai-before 2026-11-01:2026-11-30 --ai-after 2026-12-01:2026-12-31 \
  --tracker-out tracker.csv
```

| Flag | Default | What it does |
| :--- | :--- | :--- |
| `--filter` | `words7` | `words5`, `words7`, `words8`, `words10`, `question`, `comparison`, or any RE2 expression. Repeatable, and repeats are ANDed |
| `--any-filter` | off | OR the filters instead of ANDing them |
| `--min-impressions` | 10 | Drop queries below this |
| `--position` | `4:20` | Keep this average position band |
| `--max-ctr` | 1 | Keep CTR at or below this percent |
| `--brand` | none | Exclude branded queries, repeatable or comma separated |
| `--with-page` | off | Attribute each query to its best page (API only) |
| `--brief-out` | none | The per-page brief, one ranked row per page (API only) |
| `--ai-before`, `--ai-after` | none | `YYYY-MM-DD:YYYY-MM-DD` windows for the AI columns (API only) |
| `--out`, `--tracker-out` | none | The long-tail table and the 15-column tracker |

## The tracker

`templates/master-tracker.csv`, 15 columns, one row per prioritised query.

| Column | What goes in it |
| :--- | :--- |
| Query | The query exactly as Search Console reported it |
| Word Count | Words in the query, from the script |
| Ranking URL | The page that currently ranks for it, from `--with-page` or the Pages tab |
| Impressions | Classic search impressions, from the script |
| Clicks | Classic search clicks, from the script |
| CTR | Percent, two decimals |
| Position | Average position |
| AIO Presence | Checked by hand: AI Overview present or absent, and whether the site was cited |
| Content Gap | What the page does not say that the question needs |
| Proposed Change | The edit, specific enough to hand to a writer |
| Implementation Date | When it shipped |
| AI Impressions Before | Page-level, from `scope=generativeAi` for the baseline window |
| AI Impressions After | Same page, same length window, after the edit |
| AI Clicks Before | Page-level |
| AI Clicks After | Page-level |

The first seven columns come from the script. The next four are judgement. The
last four come from the API once the edit has shipped.

## A worked run

`examples/synthetic/gsc-queries.csv` is labelled fake data for a payroll site.
18 queries, of which the script keeps 10:

```bash
python3 scripts/gsc_longtail.py --from-csv examples/synthetic/gsc-queries.csv \
  --filter words7 --brand "example payroll" --out examples/synthetic/longtail.csv
```

```
Query,Word Count,Ranking URL,Impressions,Clicks,CTR,Position
how do i run payroll for a limited company with one director,12,,340,0,0.00%,12.4
what is the deadline for submitting a paye payment to hmrc,11,,210,1,0.48%,9.7
can i pay myself a salary and dividends from my limited company,12,,180,0,0.00%,14.2
what happens if i miss the paye deadline for a month,11,,96,0,0.00%,8.9
how much national insurance does a director pay on a salary,11,,88,0,0.00%,6.3
is it worth registering for the employment allowance as a one person company,13,,64,0,0.00%,11.1
how do i correct a payroll mistake from a previous tax year,12,,51,0,0.00%,7.4
what is the difference between paye and national insurance contributions,10,,44,0,0.00%,15.8
can i claim the employment allowance if i am the only employee,12,,33,0,0.00%,18.2
how do i report a late payment to hmrc without a penalty,12,,22,0,0.00%,5.5
```

The eight it dropped, and why: the two-word head term at position 1, a login page
with 18% CTR, a branded comparison, a seven-word query at 4.29% CTR, one at
position 2.2 that already wins its click, one at position 26.7 that is a ranking
problem rather than an answering problem, and one with 4 impressions.

Nine of the ten are question-shaped and cluster on two pages, a limited-company
payroll guide and a PAYE deadlines page. That grouping is what `--brief-out`
writes, with the two judgement columns left for a person:

```
Page,Queries,Impressions,Clicks,CTR,Position,Content Gap,Proposed Change,Implementation Date
https://example.com/payroll/limited-company,5,705,0,0.00%,12.4,,,
https://example.com/payroll/paye-deadlines,5,423,1,0.24%,9.5,,,
```

Two pages, not ten queries. The pages are assigned by hand in this example,
because attribution is the API's job (`--with-page`) and the example runs from a
CSV. One row of the tracker behind the first of them, finished:

| Column | Value |
| :--- | :--- |
| Query | how do i run payroll for a limited company with one director |
| Word Count | 12 |
| Ranking URL | https://example.com/payroll/limited-company |
| Impressions | 340 |
| Clicks | 0 |
| CTR | 0.00% |
| Position | 12.4 |
| AIO Presence | AI Overview present, site not cited |
| Content Gap | No single-director walkthrough, and no worked monthly example |
| Proposed Change | Numbered single-director payroll walkthrough with one worked month above the fold, direct answer in the first paragraph |
| Implementation Date | 2026-12-16 |
| AI Impressions Before | 0 |
| AI Impressions After | 0 |
| AI Clicks Before | 0 |
| AI Clicks After | 0 |

## What it does not do

- **It cannot find AI prompts.** Search Console does not expose individual
  queries for AI features, and Google says that is deliberate. The regex mining
  runs on classic search data, which finds the questions a site is associated
  with. That is a research technique, not proof that a query triggered an AI
  Overview.
- **It does not score AI visibility.** Whether the site appears in an AI Overview
  or an AI Mode answer is checked by hand, per query, and changes by country and
  by day.
- **It does not prove a page edit worked.** AI impressions and clicks are
  page-level and noisy. Compare the changed pages against pages you left alone,
  over windows of the same length, or the number means nothing.
- **It does not write the fix.** The shortlist is the input to a writer's or an
  editor's judgement about what the page is missing.
- **The thresholds are working thresholds.** They are not Google ranking rules.
  Move them, and write down why.

## Files

| Path | What it is |
| :--- | :--- |
| `SKILL.md` | The method as an agent skill: inputs, seven steps, deliverables |
| `references/regex-filters.md` | The six regexes, what they catch, how to combine them |
| `references/thresholds.md` | The prioritisation thresholds and when to move them |
| `references/measurement.md` | What Search Console reports, with dates and limits |
| `references/reading-list.md` | The four sources behind the method |
| `templates/master-tracker.csv` | The 15-column tracker, empty |
| `scripts/gsc_longtail.py` | Steps 1 and 2 against the API or an export |
| `examples/synthetic/` | The worked run above, on labelled fake data, including the brief |
| `tests/` | Unit tests for the filters, the parser and the tracker rows |

## License

MIT, Shubham Grover.
