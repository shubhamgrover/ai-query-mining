---
name: ai-query-mining
description: >-
  Mine Google Search Console for the long-tail queries a site already ranks
  for but does not answer (5+ word, question-shaped and comparison-shaped
  queries), filter them down with impressions, position and CTR thresholds,
  and turn the shortlist into edits on existing pages instead of new posts.
  Use when asked to find AI Overview or AI Mode opportunities from first-party
  search data, to explain why a page gets impressions but no clicks, to work
  out which existing URL should answer a set of long questions, or to run a
  weekly GSC-driven optimisation sprint across accounts.
---

# AI query mining

Mine the queries a site already ranks for, then fix the pages that already
appear for them. The output of one sprint is a short list of edits to existing
URLs, not a content calendar.

The premise: Google's AI features break a complex question into several related
searches, so the win is making one existing page a good source for a cluster of
related questions rather than a new page for one keyword. Google already
associates the site with those questions, which is why the page ranks for them
at all. The gap is the answer, not the ranking.

## When this applies

- The site has months of Search Console history and pages that get impressions
  with few or no clicks.
- There is an existing page for the topic, even if it answers the question
  badly.

Not for a new domain with no long-tail yet, and not a replacement for keyword
research on pages that do not exist. If nothing in the export clears the
thresholds, the site has no query to mine; say so instead of manufacturing a
shortlist.

## Inputs

Ask for what is missing, do not stall on the optional items:

- **Search Console access** to the property, API or export.
- **The service or product list**, to judge whether a query is relevant.
- **The brand name and its variants**, so branded queries can be excluded.
- **A tracker file**: copy `templates/master-tracker.csv`.

## Step 1: extract the long tail

Search Console, Performance, Search results, last six months, then Add filter,
Query, Custom (regex), Matches regex. Start at 5 to 7 words for a niche site and
8 to 10 for a site with substantial organic traffic. Run the question filter and
the comparison filter as separate passes.

Or skip the manual export:

```bash
python3 scripts/gsc_longtail.py --from-csv queries.csv --filter words7 \
  --brand "brand name" --out longtail.csv
```

The regexes, what each one catches, and why the word count is a starting point
rather than a rule: `references/regex-filters.md`.

Record per query: the query, its word count, the ranking URL, impressions,
clicks, CTR and position.

## Step 2: prioritise

Keep the queries that clear the working thresholds: 10+ impressions, average
position 4 to 20, CTR under 1%, zero or very few clicks, non-branded, directly
related to what the site sells, with an existing ranking URL, and an AI Overview
checked by hand.

The biggest opportunity is the query where Google already associates a page with
a specific question and the page does not answer it well. Thresholds and how to
move them: `references/thresholds.md`.

## Step 3: cluster by intent and by ranking URL

Group the shortlist twice: by what the searcher wants, and by the URL that
currently ranks. Each cluster should end up owned by one page. If two clusters
land on the same URL, that URL is doing two jobs badly, which is usually the
finding.

## Step 4: check AI presence by hand

For each candidate, run the query in Google and record what comes back: an AI
Overview, an AI Mode answer, the site cited or not. That observation goes in the
`AIO Presence` column.

This step cannot be automated. Search Console does not expose individual AI
prompts, so a query in the long tail is evidence of search demand, not proof
that an AI feature showed anything for it. Reporting it as the latter is the
mistake this method is most often reduced to.

## Step 5: fix the existing page

Go beyond adding an FAQ block. Depending on the intent, the addition is one or
more of:

- a direct answer in the first paragraph, in the words of the question;
- a comparison table (options, prices, capabilities, limitations);
- expert insight the page cannot get from a competitor's summary;
- an original diagram or workflow;
- a worked example with real numbers;
- a checklist someone can follow in order;
- contextual internal links to the pages that answer the next question.

Name the one you chose in the tracker. A change nobody can hand to a writer is
not a proposed change.

Do not create a page per query variant. Google advises against separate pages
for every possible search variation, and a page built for one phrasing is
thinner than the page that already ranks.

## Step 6: run the weekly sprint

Across accounts, per week: extract the long-tail queries, cluster them by intent
and ranking URL, validate AI visibility by hand, identify the missing content on
existing pages, optimise 5 to 10 priority pages, and track AI impressions and
clicks. Monthly: compare the changed pages against pages left untouched.

The 15 columns and what goes in each one: the tracker section of `README.md`.

## Step 7: measure

Track what Google now reports, not what a third-party tool estimates. Search
Console has dedicated generative AI performance reporting, AI clicks and CTR,
and since 9 December 2026 an API scope that returns generative AI impressions
and clicks. What those reports do and do not contain, with dates and limits:
`references/measurement.md`.

The measurement that decides whether the sprint worked is the comparison against
untouched pages. Without a control group, a rise in AI impressions proves
nothing.

## What a run produces

A run is not finished until these three things exist. A description of the method
is not a deliverable.

**1. The ranked shortlist.** Every query that cleared the thresholds, sorted by
impressions, with its word count, ranking page and the four metrics. One command
produces it, the tracker and the per-page brief together:

```bash
python3 scripts/gsc_longtail.py --site https://example.com/ --days 180 \
  --filter words7 --with-page \
  --tracker-out tracker.csv --brief-out brief.csv
```

**2. The per-page brief.** One row per page, ranked by total impressions across
the queries it ranks for, with the count of queries behind it. Fill the last
three columns: the gap, the change, the date. A row is finished when the change
names the exact addition, in one of the seven forms in step 5, for example
"numbered single-director payroll walkthrough with one worked month above the
fold". "Improve the content" is not a proposed change.

**3. Next week's list.** The 5 to 10 pages in brief order, the change for each,
and which tracker columns to fill once it ships. Say which queries were dropped
and why, so the next run can be compared with this one.

If the shortlist comes back empty, the artefact is that finding plus the reason
(window too short, site not yet associated with those queries, thresholds too
tight) and the one threshold to move next week.

## Files

| Path | What it is |
| :--- | :--- |
| `references/regex-filters.md` | The six regexes, what they catch, how to combine them |
| `references/thresholds.md` | The prioritisation thresholds and when to move them |
| `references/measurement.md` | What Search Console reports, with dates and limits |
| `references/reading-list.md` | The four sources behind the method |
| `templates/master-tracker.csv` | The 15-column tracker, empty |
| `scripts/gsc_longtail.py` | Steps 1 and 2 against the API or an export |
| `examples/synthetic/` | A worked run on labelled fake data |
