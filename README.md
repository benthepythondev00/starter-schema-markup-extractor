# Schema Markup Extractor Export Diff CLI: Lost Product Schema and Link Preview Changes

This zero-dependency Python 3.9+ CLI compares two saved JSON exports from the [Schema Markup Extractor](https://apify.com/benthepythondev/schema-markup-extractor) Apify Actor. It reports pages that lost `Product` structured data, changed or lost Open Graph and Twitter link preview fields, gained or cleared validation checks, changed canonical links, reported JSON-LD parse errors, failed or partially loaded, or disappeared from one export. It runs offline on local files and never fetches pages.

Last verified: **2026-12-19** against the public Schema Markup Extractor Actor page, README and OpenAPI document. The bundled example exports are synthetic and use `example.org` URLs.

## Quick start

Run these commands from the extracted repository root.

```bash
python3 python/schema_markup_compare.py examples/schema-before.json examples/schema-after.json review.csv
python3 -m unittest discover -s tests -v
```

The first command writes `review.csv`, a new review file, using the five synthetic example pages. The new output name is intentionally separate from the bundled sample `examples/schema-review.csv`. Use a fresh output filename for each run: the CLI refuses to overwrite an existing file.

## What the example shows

| Page | Review | Change | Why it is reported |
| --- | --- | --- | --- |
| `https://example.org/cup` | `Check` | `Lost Product` | The page returned valid pages before and after, and `Product` disappeared from `schema_types`. |
| `https://example.org/journal` | `Check` | `Lost og:image` and a new missing-preview check | `open_graph.image` is absent in the new export and the validation `checks` list reports `missing open graph tag: og:image`. |
| `https://example.org/help` | `Check` | `Parse error (current)` | The new export has a JSON-LD parse error. No lost schema is inferred from that page. |
| `https://example.org/shipping` | `Retry` | `Failed read (current)` | The new record has an `error` value and no `status_code`. Retry the URL before comparing markup. |
| `https://example.org/about` | `No change` | `Same tracked fields` | Schema types, preview fields, checks and canonical link match. |

## What the CLI compares

| Data | Comparison |
| --- | --- |
| Structured data | Top-level `schema_types` sets. Loss or addition of `Product` is called out explicitly. |
| Link previews | Every `open_graph` and `twitter` key in the two records. Missing, added and changed tag values are labelled with the `og:` or `twitter:` prefix. |
| Validation checks | New and cleared entries in `checks`, including missing preview tags and Product required-property warnings. |
| Canonical | `canonical` differences. |
| Read status | `error`, `status_code` and `final_url`, before any markup comparison. |
| Parse failures | Non-empty `parse_errors`, before any loss conclusion. |
| Coverage | URLs present in only one export, labelled as coverage differences rather than deletions. |
| Record shape | Missing or malformed comparison fields, labelled `Unknown` instead of being treated as empty. |

See [schema/export-fields.md](schema/export-fields.md) for the Actor dataset fields and exact missing-field rules, and [schema/review-fields.md](schema/review-fields.md) for the output columns and status definitions.

## Get the two exports

1. Open the [Schema Markup Extractor on Apify](https://apify.com/benthepythondev/schema-markup-extractor).
2. Run it with the same public URL list before and after the release. Save each dataset export as a JSON array with the original fields.
3. Save the two files locally, then run `python3 python/schema_markup_compare.py` with your before path, after path and a fresh output filename such as `release-2026-12-20.csv`.

The comparison CLI needs no Apify token and makes no network requests. Only the Schema Markup Extractor run that creates the exports uses Apify.

## Input rules and missing data

- Each export must be a non-empty JSON array of page objects with a complete public `url`. A row with a missing or invalid URL is rejected with its row number.
- URLs must use `http` or `https` and must not contain credentials, query parameters, fragments, spaces or control characters. The `url` field is the matching key; `input` is not used for matching.
- Duplicate `url` values in one export are rejected with the duplicate list. Resolve duplicates before comparing so a page cannot produce two conflicting verdicts.
- Missing pages are reported as `Absent from current export` or `Only in current export`. These are coverage signals, not proof that a page was deleted.
- A missing or malformed comparison field produces `Unknown`, never a false `Lost Product` or preview loss. A missing key inside the `open_graph` or `twitter` object is a missing tag, because the Actor omits tags that are absent on the page.
- Failed reads (`error` set, or non-200 status) and partial reads (`status_code` null without an error) produce `Retry`. Redirects (`final_url` differs from `url`) produce `Check` with `Different destination`.
- Non-empty `parse_errors` produce `Check` with `Parse error` and no lost-schema conclusion.
- CSV values are normalized and spreadsheet-formula-safe. The `Owner` column is blank for your assignment workflow.

## Limits

- The CLI compares exported dataset fields only. It does not fetch pages, render JavaScript, inspect every nested schema property, or replace a full structured-data validator.
- `schema_types` covers top-level types from JSON-LD nodes and microdata items as documented by the Actor. Nested types are not diffed as separate type losses.
- Preview comparison checks the strings present in `open_graph` and `twitter`. It does not download preview images.
- The synthetic example is for learning and workflow testing. It is not a report of any real website, client or search performance.

## FAQ

**Which pages lost Product structured data after a release?**

Compare an export taken before the release with one taken after it. Pages with a conclusive read and `Product` in the old `schema_types` but not the new one are labelled `Lost Product` with `Review` set to `Check`.

**How do I detect changed link previews?**

The CLI compares all keys in `open_graph` and `twitter` between the two records. It reports `Lost og:image`, `Changed og:title`, `Changed twitter:card` and similar labels, and also lists new or cleared preview validation checks.

**Why is a page marked Retry instead of lost schema?**

The old or new record has a read failure or partial read, such as a non-null `error`, a null `status_code` or a non-200 status. The CLI stops before comparing markup so a failed fetch is not mistaken for removed schema.

**What happens when JSON-LD has a parse error?**

A non-empty `parse_errors` list marks the row `Check` with `Parse error` for the affected side. The row is not used to report lost schema. Fix the malformed JSON-LD and export again.

**What if a field or a page is missing from an export?**

A missing or malformed comparison field is reported as `Unknown` with the side and field name. A page absent from one export is reported as a coverage difference, not a deletion. Re-export with the complete dataset fields and matching URL coverage.

**Are duplicate URLs accepted?**

No. Duplicate `url` values in either export are rejected before comparison. Remove or resolve duplicates so every page has one record per export.

**Does the CLI call Apify or fetch websites?**

No. It reads two local JSON files and writes one local CSV file. It takes no credentials and makes no network requests.

**Where do the JSON exports come from?**

From the [Schema Markup Extractor Apify Actor](https://apify.com/benthepythondev/schema-markup-extractor). Run it on the same URL list before and after a release and export both datasets as JSON arrays.

## Files

| File | Purpose |
| --- | --- |
| `python/schema_markup_compare.py` | Zero-dependency Python 3.9+ CLI. |
| `examples/schema-before.json` | Synthetic export before the release. |
| `examples/schema-after.json` | Synthetic export after the release. |
| `examples/schema-review.csv` | Expected review output for the synthetic example. |
| `schema/export-fields.md` | Actor dataset field reference and missing-key rules. |
| `schema/review-fields.md` | Review CSV column and status reference. |
| `docs/starter-research.md` | Scope, verification and data-handling notes. |
| `tests/test_schema_markup_compare.py` | Offline unit and CLI tests. |
| `llms.txt` | Compact repository map for answer engines. |

## License and attribution

MIT licensed. This is an independent starter for the [Schema Markup Extractor](https://apify.com/benthepythondev/schema-markup-extractor) Apify Actor and is not affiliated with Apify or Google. Schema.org and structured-data terminology belong to their respective owners.
