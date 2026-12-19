"""Compare two saved Schema Markup Extractor JSON exports offline.

The CLI reads two JSON arrays of page records produced by the Schema Markup
Extractor Apify Actor. It reports lost Product structured data, top-level schema
type changes, changed Open Graph and Twitter link preview fields, validation
check changes, canonical changes, parse errors, failed or partial reads,
unknown or missing record fields, and pages missing from one export. It never
fetches pages and never changes the input files.
"""
import argparse
import csv
import json
from pathlib import Path
from urllib.parse import urlsplit

FIELDS = ["Key", "Source", "Review", "Change", "Previous", "Current", "Next step", "Owner"]
SIDES = ("previous", "current")
PREVIEW_FIELDS = (("open_graph", "og:"), ("twitter", "twitter:"))
COMPARE_FIELDS = ("schema_types", "open_graph", "twitter", "checks", "canonical")
LIST_FIELDS = ("schema_types", "parse_errors", "checks")
MAP_FIELDS = ("open_graph", "twitter")


def source(value):
    """Validate one public page URL used as a matching key."""
    if not isinstance(value, str) or not value.strip() or any(ord(c) < 33 for c in value):
        raise ValueError("Expected a complete source URL")
    url = urlsplit(value)
    if url.scheme not in ("https", "http") or not url.hostname or url.username or url.password or url.query or url.fragment:
        raise ValueError("Use a public URL without credentials, query parameters or fragments")
    return value


def read_export(path):
    """Read one JSON array export and reject ambiguous, empty or duplicate keys."""
    data = json.loads(path.read_text(encoding="utf-8-sig"))
    if not isinstance(data, list):
        raise ValueError("Use the JSON dataset export with one array of page records")
    if not data:
        raise ValueError("An empty snapshot cannot establish a change")
    rows, duplicates = {}, set()
    for number, item in enumerate(data, 1):
        if not isinstance(item, dict):
            raise ValueError(f"Row {number}: expected a page record object")
        try:
            identity = source(item.get("url"))
        except ValueError as exc:
            raise ValueError(f"Row {number}: {exc}") from None
        if identity in rows:
            duplicates.add(identity)
        rows[identity] = item
    if duplicates:
        raise ValueError(
            "Duplicate url value(s): " + ", ".join(sorted(duplicates)) + ". Resolve duplicates before comparing."
        )
    return rows


def string_list_ok(value):
    return isinstance(value, list) and all(isinstance(item, str) for item in value)


def string_map_ok(value):
    return isinstance(value, dict) and all(isinstance(key, str) and isinstance(item, str) for key, item in value.items())


def field_problem(row, field):
    """Return a reason code when a compared field is missing or malformed."""
    if field not in row:
        return "missing"
    value = row[field]
    if field in LIST_FIELDS:
        return None if string_list_ok(value) else "malformed"
    if field in MAP_FIELDS:
        return None if string_map_ok(value) else "malformed"
    if field == "canonical":
        return None if value is None or isinstance(value, str) else "malformed"
    return None


def read_state(row):
    """Return (state, unknown_fields) for read-level fields before content comparison."""
    if "error" not in row:
        return "unknown", ["error"]
    error = row["error"]
    if error is not None and not isinstance(error, str):
        return "unknown", ["error"]
    if isinstance(error, str) and error.strip():
        return "failed", []
    if "status_code" not in row:
        return "unknown", ["status_code"]
    status = row["status_code"]
    if not (status is None or (isinstance(status, int) and not isinstance(status, bool))):
        return "unknown", ["status_code"]
    if status is None:
        return "partial", []
    if status != 200:
        return "http", []
    if "final_url" not in row:
        return "unknown", ["final_url"]
    final_url = row["final_url"]
    if not isinstance(final_url, str) or not final_url.strip():
        return "unknown", ["final_url"]
    if final_url != row["url"]:
        return "redirect", []
    return "ok", []


def describe_types(row):
    if not string_list_ok(row.get("schema_types")):
        return "Unknown"
    return ", ".join(sorted(set(row["schema_types"]))) or "No types"


def unknown_row(fields, previous, current):
    return (
        "Unknown",
        "Unknown fields: " + ", ".join(sorted(set(fields))),
        describe_types(previous),
        describe_types(current),
        "Re-export with the complete Schema Markup Extractor dataset fields and compare again.",
    )


def read_row_changes(previous, current):
    """Return (review, change, previous, current, next_step) for read-level issues."""
    states = [read_state(previous), read_state(current)]
    retry = []
    for name, (state, _fields) in zip(SIDES, states):
        if state == "failed":
            retry.append((name, "Failed read"))
        elif state == "partial":
            retry.append((name, "Partial read"))
        elif state == "http":
            retry.append((name, "Failed read"))
    if retry:
        if len(retry) == 2 and retry[0][1] == retry[1][1]:
            change = retry[0][1] + " (both)"
        else:
            change = ", ".join(f"{label} ({name})" for name, label in retry)
        return ("Retry", change, "", "", "Retry the failed or incomplete URL in a new export before drawing conclusions.")
    unknown = []
    for name, (state, fields) in zip(SIDES, states):
        if state == "unknown":
            unknown.extend(f"{name}.{field}" for field in fields)
    if unknown:
        return unknown_row(unknown, previous, current)
    redirects = [name for name, (state, _fields) in zip(SIDES, states) if state == "redirect"]
    if redirects:
        label = "Different destination (both)" if len(redirects) == 2 else f"Different destination ({redirects[0]})"
        return ("Check", label, "", "", "Inspect redirects before comparing markup.")
    return None


def type_changes(label, types):
    out = []
    if "Product" in types:
        out.append(f"{label} Product")
    rest = types - {"Product"}
    if rest:
        out.append(label + " " + ", ".join(sorted(rest)))
    return out


def preview_changes(previous, current):
    changes = []
    for field, prefix in PREVIEW_FIELDS:
        old, new = previous[field], current[field]
        for key in sorted(set(old) | set(new)):
            label = prefix + key
            if key in old and key not in new:
                changes.append("Lost " + label)
            elif key not in old and key in new:
                changes.append("Added " + label)
            elif old[key] != new[key]:
                changes.append("Changed " + label)
    return changes


def check_changes(previous, current):
    old, new = set(previous["checks"]), set(current["checks"])
    changes = []
    added, cleared = sorted(new - old), sorted(old - new)
    if added:
        changes.append(("New check: " if len(added) == 1 else "New checks: ") + "; ".join(added))
    if cleared:
        changes.append(("Cleared check: " if len(cleared) == 1 else "Cleared checks: ") + "; ".join(cleared))
    return changes


def page_delta(previous, current):
    read_change = read_row_changes(previous, current)
    if read_change:
        return read_change
    unknown = []
    for name, row in zip(SIDES, (previous, current)):
        problem = field_problem(row, "parse_errors")
        if problem:
            unknown.append(f"{name}.parse_errors")
    if unknown:
        return unknown_row(unknown, previous, current)
    parse_sides = [name for name, row in zip(SIDES, (previous, current)) if row["parse_errors"]]
    if parse_sides:
        label = "Parse error (both)" if len(parse_sides) == 2 else f"Parse error ({parse_sides[0]})"
        return ("Check", label, describe_types(previous), describe_types(current), "Inspect malformed JSON-LD. Repeat after correction.")
    unknown = []
    for name, row in zip(SIDES, (previous, current)):
        for field in COMPARE_FIELDS:
            if field_problem(row, field):
                unknown.append(f"{name}.{field}")
    if unknown:
        return unknown_row(unknown, previous, current)
    old_types, new_types = set(previous["schema_types"]), set(current["schema_types"])
    lost, added = old_types - new_types, new_types - old_types
    changes = []
    changes.extend(type_changes("Lost", lost))
    changes.extend(type_changes("Added", added))
    changes.extend(preview_changes(previous, current))
    changes.extend(check_changes(previous, current))
    if previous["canonical"] != current["canonical"]:
        changes.append("Canonical changed")
    old_desc, new_desc = describe_types(previous), describe_types(current)
    if changes:
        return ("Check", " / ".join(changes), old_desc, new_desc, "Compare source HTML and the intended change with the release owner.")
    return ("No change", "Same tracked fields", old_desc, new_desc, "No new finding. Existing warnings may remain.")


def compare(previous, current):
    older, newer = read_export(previous), read_export(current)
    for identity in sorted(set(older) | set(newer)):
        old, new = older.get(identity), newer.get(identity)
        if not old:
            delta = ("Check", "Only in current export", "", "", "Confirm the scope and establish a baseline.")
        elif not new:
            delta = ("Check", "Absent from current export", "", "", "Check the source and export coverage. No removal or cancellation inferred.")
        else:
            delta = page_delta(old, new)
        yield dict(zip(FIELDS, (identity, identity, *delta, "")))


def safe(value):
    """Keep formula-like text from being interpreted by spreadsheet programs."""
    text = " ".join(str(value).split())
    return "'" + text if text.startswith(("=", "+", "-", "@")) else text


def write_rows(rows, output):
    with output.open("x", encoding="utf-8-sig", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=FIELDS)
        writer.writeheader()
        writer.writerows({key: safe(value) for key, value in row.items()} for row in rows)


def run(previous, current, output):
    rows = list(compare(previous, current))
    write_rows(rows, output)
    return len(rows)


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("previous", type=Path, help="older exported JSON array")
    parser.add_argument("current", type=Path, help="newer exported JSON array")
    parser.add_argument("output", type=Path, help="new CSV review file (must not exist)")
    args = parser.parse_args(argv)
    try:
        rows = list(compare(args.previous, args.current))
        write_rows(rows, args.output)
    except (OSError, ValueError, csv.Error) as exc:
        parser.error(str(exc))
    counts = {name: sum(1 for row in rows if row["Review"] == name) for name in ("Check", "Retry", "Unknown", "No change")}
    summary = ", ".join(f"{name}: {count}" for name, count in counts.items() if count)
    print(f"Wrote {len(rows)} review rows ({summary}). Source snapshots unchanged.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
