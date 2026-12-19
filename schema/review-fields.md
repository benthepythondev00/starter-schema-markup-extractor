# Review CSV Fields and Statuses

The CLI writes one CSV row for every URL found in either export, sorted by URL. The output file is created with UTF-8 BOM for spreadsheet compatibility and must not already exist.

## Columns

| Column | Meaning |
| --- | --- |
| `Key` | The public `url` used to match the page across exports. |
| `Source` | The same URL for direct inspection. |
| `Review` | One of `Check`, `Retry`, `Unknown` or `No change`. |
| `Change` | The detected difference or reason the row is inconclusive. Multiple changes are separated by ` / `. |
| `Previous` | Top-level schema types in the previous export, or `No types`, or `Unknown` when the field cannot be read. Blank for failed reads, partial reads, redirects and coverage-only rows. |
| `Current` | Top-level schema types in the current export, with the same rules as `Previous`. |
| `Next step` | A short action for the reviewer. |
| `Owner` | Always blank when generated. Assign owners in a separate working copy. |

## Review statuses

| Status | When it is used | What to do |
| --- | --- | --- |
| `Check` | Conclusive reads show lost or added schema types, changed preview tags, new or cleared checks, a changed canonical link, a parse error, a different final destination, or a page present in only one export. | Inspect the source page and the intended release change with the release owner. Inspect malformed JSON-LD before repeating. |
| `Retry` | A read failed (`error` set or non-200 status) or was partial (`status_code` null without an error). | Re-export the URL and compare again before drawing conclusions. |
| `Unknown` | A compared field or read-status field is missing or malformed, so the record cannot support a verdict. | Re-export with the complete Schema Markup Extractor dataset fields. |
| `No change` | Both reads are conclusive and schema types, preview tags, checks and canonical link match. | No new finding. Existing warnings may remain. |

## Change labels

- `Lost Product` and `Added Product` identify changes to the `Product` top-level type.
- `Lost <Type>`, `Added <Type>` identify other top-level schema type changes.
- `Lost og:image`, `Changed og:title`, `Added twitter:card` identify link preview changes from `open_graph` and `twitter`.
- `New check: ...` and `Cleared check: ...` identify changes in the validation `checks` list.
- `Canonical changed` identifies a canonical link difference.
- `Parse error (previous)`, `Parse error (current)` or `Parse error (both)` identify malformed JSON-LD.
- `Different destination (previous)`, `Different destination (current)` or `Different destination (both)` identify a `final_url` that differs from `url`.
- `Failed read (...)`, `Partial read (...)` and `Unknown fields: ...` explain inconclusive rows.
- `Absent from current export` and `Only in current export` identify coverage differences.

## Safety rules

- Formula-like cell text is normalized and prefixed with an apostrophe so spreadsheet programs treat it as text.
- Existing output files are never overwritten. Choose a fresh filename for each run.
- Input exports are read-only. The CLI never modifies them and makes no network requests.
- Duplicate URLs and invalid URLs reject the export with a clear error before any CSV is written.
