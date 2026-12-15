# The regex filters

Six expressions, each pasted into Search Console at Performance, Search results,
Add filter, Query, Custom (regex), Matches regex. `scripts/gsc_longtail.py`
carries the same six as `--filter words5`, `words7`, `words8`, `words10`,
`question` and `comparison`.

| Query type | Regex |
| :--- | :--- |
| 5+ word queries | `^(\S+\s+){4,}\S+$` |
| 7+ word queries | `^(\S+\s+){6,}\S+$` |
| 8+ word queries | `^(\S+\s+){7,}\S+$` |
| 10+ word queries | `^(\S+\s+){9,}\S+$` |
| Question-based queries | `(?i)^(how\|what\|why\|when\|where\|which\|can\|does\|is\|should)\b` |
| Comparison queries | `(?i)\b(vs\|versus\|difference\|compare\|better\|alternative)\b` |

The pipes in the last two rows are written escaped in this table so the table
renders. Paste them as plain `|`. An expression with backslashes in front of
every pipe is the most common reason a copied filter returns nothing.

## What the word-count filters actually do

They mean **at least** N words, not exactly N. `{4,}` asks for four or more
repeats of "one non-space run followed by whitespace" before the final token, so
the 5+ filter also returns 9-word and 14-word queries. That is intended: the
long tail is everything past the cut, and an exact-length filter would fragment
the same question across several exports. Sort by word count in the sheet if you
want to read it in order.

`(?i)` has to be the first thing in the expression. RE2 has no lookarounds, so
an expression that relies on them will not run in Search Console.

## Choosing the starting word count

| Site type | Start at | Why |
| :--- | :--- | :--- |
| Niche site, one service line | 5 to 7 words | The whole query set is small; a longer filter leaves almost nothing |
| Site with substantial organic traffic | 8 to 10 words | Enough volume that the unanswered questions sit further out |

Move the cut after one run, not before it. If the 8+ export gives you eleven
queries, drop to 5. If it gives you four thousand, go up.

## Combining filters

The Search Console UI applies one regex per custom filter, and two filters
combine with AND. So "7+ words AND question-shaped" is two filters in one view,
and "7+ words OR comparison" needs two exports merged, because the UI cannot OR
across the query dimension.

The script does both: `--filter words7 --filter question` ANDs them, and adding
`--any-filter` ORs them. In OR mode against the API it runs one request per
filter, because a single server-side regex would drop the other branches.

## Branded queries

Branded queries click the site whatever the page says, so they are noise in this
analysis. The API has a `brandedClassification` filter (`BRANDED`,
`NON_BRANDED`, `equals` only) but it cannot be combined with a query filter in
the same request, and it is only available on top-level properties with enough
volume. The script therefore excludes brands client-side with `--brand`, which
works on an export and on the API alike.
