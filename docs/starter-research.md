# Starter Research and Verification Notes

Verified on **2026-12-19** against the public Schema Markup Extractor Actor pages and documented output fields.

## Product reference

- **Actor page:** https://apify.com/benthepythondev/schema-markup-extractor
- **Actor markdown twin:** https://apify.com/benthepythondev/schema-markup-extractor.md
- **Actor OpenAPI document:** https://apify.com/benthepythondev/schema-markup-extractor/api/openapi
- All three public pages answered HTTP 200 on 2026-12-19.
- The public README documents one dataset item per page with `input`, `url`, `final_url`, `domain`, `status_code`, `json_ld_block_count`, `schema_node_count`, `schema_types`, `schema_nodes`, `parse_errors`, `title`, `meta_description`, `canonical`, `open_graph`, `twitter`, `microdata_items`, `formats_found`, `checks`, `check_count` and `error`.

## What this starter adds

The private test that motivated this starter answered one buyer question: which pages lost Product structured data or a link preview after a release? This public starter turns that test into a standalone, offline agency CLI:

- Compares two saved JSON exports without calling Apify or fetching websites.
- Reports lost or added top-level schema types and calls out `Product` explicitly.
- Compares all documented `open_graph` and `twitter` tag fields, not only validation warnings.
- Separates failed reads, partial reads, redirects, parse errors, unknown or missing record fields, duplicate URLs and missing pages.
- Produces a spreadsheet-safe review CSV with a blank `Owner` column and a fresh output file each run.
- Ships a reproducible synthetic example with five outcomes and independent offline tests.

## Field and behavior checks

The synthetic examples in `examples/` use the documented Actor dataset shape with all 20 fields on each record. The behavior rules were checked against the public README wording:

- The Actor returns one row per page and reads server-returned HTML without rendering JavaScript.
- `open_graph` holds all `og:*` tags as an object with keys without the `og:` prefix.
- `twitter` holds all `twitter:*` tags as an object with keys without the `twitter:` prefix.
- `parse_errors` holds malformed JSON-LD errors, and a parse error does not fail the whole run.
- `checks` holds validation issues such as missing preview tags and missing required properties for common schema types.
- A request failure returns an `error` string with null request metadata and empty schema lists.

The CLI treats a request failure as `Retry`, not as lost markup. It treats a missing or malformed comparison field as `Unknown`, a missing key inside `open_graph` or `twitter` as a missing tag, and any duplicate `url` as an export error.

## Example outcomes

The synthetic example pair covers:

1. `Lost Product` when a conclusive page loses `Product`.
2. `Lost og:image` plus a new missing-preview check when a sharing image disappears.
3. `Parse error (current)` when the new JSON-LD is malformed, without claiming lost schema.
4. `Failed read (current)` when the new request failed, with `Review` set to `Retry`.
5. `No change` for a page whose tracked fields match.

No live Actor run was needed or made for this starter. The example data uses fictional `example.org` pages and synthetic values.

## Verification performed

- Offline unit tests cover the bundled example, every status branch, missing keys, duplicates, URL rejection, output safety and the literal CLI command.
- The README quickstart commands were run from a fresh anonymous archive download of the public repository, writing a new `review.csv` separate from `examples/schema-review.csv`.
- Every published file was checked by anonymous raw readback, and the downloaded archive was checked to contain only the allowlisted clean files.
- The CLI checks all field names and missing-key behavior against `schema/export-fields.md`.

## Data handling

- Inputs are local JSON files. The CLI takes no credentials and makes no network requests.
- Exports may contain public page titles, URLs, descriptions and structured data. Keep client exports private and share only the review rows your client expects.
- URLs with credentials, query strings or fragments are rejected so matching stays unambiguous and private query values do not enter the review file.
- CSV cells are normalized and formula-safe to avoid spreadsheet execution of cell text.

## Scope limits

- The CLI compares saved export fields and does not fetch pages, render JavaScript or download preview images.
- It does not inspect every nested structured-data property or replace a specialized validator.
- It does not measure search performance or search result features. It reports markup and preview differences for human review.
- The starter is an independent MIT-licensed developer tool for the Schema Markup Extractor Apify Actor and is not affiliated with Apify or Google.
