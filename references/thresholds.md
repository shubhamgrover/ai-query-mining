# Prioritisation thresholds

These are working thresholds, not Google ranking rules. They exist to cut a
thousand-row export down to a shortlist someone can act on this week.

| Signal | Working filter | Why |
| :--- | :--- | :--- |
| Impressions | 10+ | Below that the numbers are noise, and a 0% CTR on 4 impressions means nothing |
| Average position | 4 to 20 | 1 to 3 already wins the click; past 20 the page is not yet associated with the query, so the job is ranking, not answering |
| CTR | Below 1% | At a page-one-ish position, a CTR that low usually means the snippet does not match the question |
| Clicks | Zero or very low | The same signal as CTR, read as an absolute |
| Query length | 5 to 10+ words | Where the specific, unanswered questions live |
| Brand type | Non-branded preferred | Branded queries click anyway, so they prove nothing about the answer |
| Relevance | Directly related to what the site sells or does | A question the business cannot answer is not an opportunity |
| Existing ranking URL | Available | This method improves pages that exist; no URL makes it a content brief, which is a different job |
| AI Overview presence | Checked by hand | Search Console does not expose it per query |

## The one rule that matters more than the table

The biggest opportunity is the query where Google already associates a page with
a specific question and that page does not answer it well. Position 8 with 300
impressions and no clicks on a page that never addresses the question is worth
more than position 4 on a page that already answers it and just has a weak
title.

## Moving them

Change one threshold at a time and write down why, because the next run needs to
be comparable.

- **Nothing left after filtering.** Widen the window to 12 months, drop the word
  count to 5, or lower `--min-impressions`. If it is still empty, the site has
  no long tail to mine yet. Say so.
- **Two hundred rows left.** Raise the word count, raise `--min-impressions`, or
  narrow the position band. A shortlist nobody can action is the same as no
  shortlist.
- **Everything is at position 30+.** The site is not associated with these
  queries yet. The honest output is that this is a ranking and content problem,
  not a page-edit problem.

The script's defaults are the table above: `--min-impressions 10`,
`--position 4:20`, `--max-ctr 1`.
