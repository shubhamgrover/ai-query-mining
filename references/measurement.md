# What Search Console actually reports

The method depends on Google's own numbers, so it is worth knowing exactly what
exists and when it arrived. Dates are the announcement dates.

| Date | What landed | What it gives you |
| :--- | :--- | :--- |
| 3 June 2026 | Dedicated Search generative AI performance reports in Search Console | Impressions for the site in AI Overviews and AI Mode, separate from classic search |
| 1 December 2026 | AI query groups and impression share, AI clicks and CTR, generative AI reporting for platform properties, unified overview | Query groups for AI features, with impressions per group and a 5-segment impression share range |
| 9 December 2026 | Generative AI data in the Search Analytics API (`scope: generativeAi`) | Clicks, impressions and CTR from generative AI features, pullable programmatically, data back to 18 May 2026 |

## What the December API scope gives you

- `scope: "generativeAi"` on `searchAnalytics/query`, with `type` set to `web`,
  `webMultimodal` or `discover`.
- Clicks, impressions and CTR, grouped by page, country, device or date.
- **No average position and no query-level breakdown.** Google's own post says
  both are excluded, matching the reports in the product.

That last point decides how the tracker's AI columns work. AI impressions and
clicks cannot be recorded per query, only per page. `scripts/gsc_longtail.py`
fills them from the page each query ranks with, using `--ai-before` and
`--ai-after` for the two windows.

## Why query groups are not the same as queries

AI-driven searches are long, conversational and often one of a kind. Google's
stated reason for grouping them is privacy: it cannot expose individual AI
queries. The query groups card is organised into top, trending up and trending
down, with impressions per group and an impression share shown as a range
(0-20%, 20-40%, 40-60%, 60-80%, 80-100%) for groups with more than 100
impressions. It is also being rolled out to a subset of properties first, so
some properties will not have it yet.

## What this means for the method

- The regex mining in step 1 runs on **classic search** query data. It finds the
  questions a site is associated with. It does not find AI prompts.
- A query in the long tail is **not** proof that Google showed an AI Overview or
  an AI Mode answer for it. Presence is checked by hand, per query, in step 4.
- AI impressions and clicks are real first-party numbers now, but they are
  page-level. A before and after comparison has to be made on the same page, over
  comparable windows.
- Third-party GEO tools estimate. Where a first-party number exists, use it and
  say which one you used.

Sources: the Search Console API reference for `searchAnalytics/query`, and
Google Search Central's posts of 1 and 9 December 2026 (linked in
`reading-list.md`).
