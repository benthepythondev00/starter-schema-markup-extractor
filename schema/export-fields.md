# Schema Markup Extractor Export Fields

The CLI expects the JSON dataset export from the Schema Markup Extractor Apify Actor: one JSON array with one object per page. The Actor documents these fields in its public README and output example. The synthetic files in `examples/` use the same shape.

## Fields compared or used as keys

| Field | Type | Role in the comparison |
| --- | --- | --- |
| `url` | string | Matching key. Must be a complete public `http` or `https` URL with no credentials, query string, fragment, spaces or control characters. A row without a valid `url` is rejected with its row number. |
| `error` | null or string | A non-empty string means a failed read. `null` means no request error was reported. A missing or non-string value makes the row `Unknown`. |
| `status_code` | integer or null | `200` is expected for a successful read. `null` with `error` null is a partial read (`Retry`). A non-200 integer is a failed read (`Retry`). A missing or non-integer value makes the row `Unknown`. |
| `final_url` | string or null | Must match `url` for a direct comparison. A different value makes the row `Check` with `Different destination`. A missing, null or blank value after a 200 status makes the row `Unknown`. |
| `parse_errors` | array of strings | Non-empty values make the row `Check` with `Parse error`, with no lost-schema conclusion. A missing or malformed field makes the row `Unknown`. |
| `schema_types` | array of strings | Compared as sets. Lost `Product` is reported first when present, then other lost or added top-level types. A missing or malformed field makes the row `Unknown`. |
| `open_graph` | object of string keys to string values | Keys are the `og:*` tags without the `og:` prefix. Missing, added or changed values are reported with the `og:` prefix. A missing or malformed top-level field makes the row `Unknown`; a key absent inside the object is a missing tag on that page. |
| `twitter` | object of string keys to string values | Keys are the `twitter:*` tags without the `twitter:` prefix. Same comparison and missing-field rules as `open_graph`, reported with the `twitter:` prefix. |
| `checks` | array of strings | Compared as sets. New and cleared entries are listed. A missing or malformed field makes the row `Unknown`. |
| `canonical` | string or null | A difference is reported as `Canonical changed`. A missing or malformed field makes the row `Unknown`. `null` means the Actor did not find a canonical link. |

## Other fields returned by the Actor

These fields are part of the Actor dataset and are validated as present in the bundled examples. The comparison CLI does not use them to decide a change, but keeps them when you save the original export.

| Field | Type | Meaning |
| --- | --- | --- |
| `input` | string | Original input target. Not used for matching; use `url`. |
| `domain` | string | Host from the final URL. |
| `json_ld_block_count` | integer | Number of JSON-LD script blocks parsed. |
| `schema_node_count` | integer | Number of extracted schema nodes. |
| `schema_nodes` | array of objects | Parsed structured data nodes. |
| `title` | string or null | Page title. |
| `meta_description` | string or null | Meta description. |
| `microdata_items` | array of objects | Top-level itemscope microdata items. |
| `formats_found` | array of strings | Formats found on the page, such as `json-ld`, `microdata`, `open-graph` and `twitter`. |
| `check_count` | integer | Number of entries in `checks`. |

## Missing keys, missing tags and missing pages

- **Missing key in the record:** when a compared field is absent or has the wrong type, the row is `Unknown` with the side and field name in `Change`. No lost markup or preview change is inferred.
- **Missing tag inside `open_graph` or `twitter`:** the Actor writes only tags found on the page, so a key absent from the object means that tag was not present. Comparing `{..., "image": "..."}` with an object without `image` reports `Lost og:image`.
- **Missing page:** a URL present in only one export is reported as `Absent from current export` or `Only in current export` with `Review` set to `Check`. This is a coverage signal, not proof of removal or cancellation.
- **Missing `url` or invalid URL:** the export is rejected before comparison. Every page must have one valid public URL.
- **Duplicate `url`:** the export is rejected with the duplicate list. The CLI never merges conflicting rows for the same URL.
- **No JSON-LD at all:** a successful read with an empty `schema_types` list is valid and shown as `No types`. This is different from a failed read or a missing field.

## Example

See `examples/schema-before.json` and `examples/schema-after.json` for synthetic records covering lost `Product`, lost `og:image`, a JSON-LD parse error, a failed read and an unchanged page.
