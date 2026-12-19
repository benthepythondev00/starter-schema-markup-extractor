"""Offline tests for the Schema Markup Extractor export comparison CLI."""
import csv
import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

BASE = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(BASE / "python"))
import schema_markup_compare as cli  # noqa: E402


def record(url, **overrides):
    data = {
        "input": url,
        "url": url,
        "final_url": url,
        "domain": "example.org",
        "status_code": 200,
        "json_ld_block_count": 1,
        "schema_node_count": 1,
        "schema_types": ["Product"],
        "schema_nodes": [],
        "parse_errors": [],
        "title": "Sample page",
        "meta_description": None,
        "canonical": url,
        "open_graph": {
            "title": "Sample page",
            "type": "website",
            "url": url,
            "image": url + "/poster.png",
        },
        "twitter": {"card": "summary"},
        "microdata_items": [],
        "formats_found": ["json-ld", "open-graph", "twitter"],
        "checks": [],
        "check_count": 0,
        "error": None,
    }
    data.update(overrides)
    return data


class ExportComparisonTests(unittest.TestCase):
    def setUp(self):
        work = tempfile.TemporaryDirectory()
        self.addCleanup(work.cleanup)
        self.tmp = Path(work.name)

    def write(self, name, rows):
        path = self.tmp / name
        path.write_text(json.dumps(rows), encoding="utf-8")
        return path

    def rows(self, previous, current):
        return list(cli.compare(self.write("before.json", previous), self.write("after.json", current)))

    def test_bundled_example_is_reproducible(self):
        output = self.tmp / "fresh-review.csv"
        cli.run(BASE / "examples" / "schema-before.json", BASE / "examples" / "schema-after.json", output)
        self.assertEqual(output.read_bytes(), (BASE / "examples" / "schema-review.csv").read_bytes())
        rows = list(cli.compare(BASE / "examples" / "schema-before.json", BASE / "examples" / "schema-after.json"))
        self.assertEqual(
            [row["Change"] for row in rows],
            [
                "Same tracked fields",
                "Lost Product",
                "Parse error (current)",
                "Lost og:image / New check: missing open graph tag: og:image",
                "Failed read (current)",
            ],
        )
        self.assertEqual([row["Review"] for row in rows], ["No change", "Check", "Check", "Check", "Retry"])

    def test_failed_partial_parse_redirect_and_unknown_are_distinct(self):
        url = "https://example.org/a"
        previous = record(url)
        failed = record(url, schema_types=[], error="Example request failed", status_code=None, final_url=None)
        row = self.rows([previous], [failed])[0]
        self.assertEqual((row["Review"], row["Change"], row["Previous"], row["Current"]), (
            "Retry", "Failed read (current)", "", ""
        ))

        partial = record(url, schema_types=[], status_code=None, final_url=None)
        row = self.rows([previous], [partial])[0]
        self.assertEqual((row["Review"], row["Change"]), ("Retry", "Partial read (current)"))

        broken = record(url, schema_types=[], parse_errors=["Expecting value: line 1 column 1"])
        row = self.rows([previous], [broken])[0]
        self.assertEqual((row["Review"], row["Change"]), ("Check", "Parse error (current)"))
        self.assertNotIn("Lost Product", row["Change"])

        redirected = record(url, final_url="https://example.org/other")
        row = self.rows([previous], [redirected])[0]
        self.assertEqual((row["Review"], row["Change"]), ("Check", "Different destination (current)"))

        missing_status = record(url)
        del missing_status["status_code"]
        row = self.rows([previous], [missing_status])[0]
        self.assertEqual((row["Review"], row["Change"]), ("Unknown", "Unknown fields: current.status_code"))
        self.assertNotIn("Lost Product", row["Change"])

    def test_missing_keys_are_unknown_not_empty_or_lost(self):
        url = "https://example.org/product"
        previous = record(url, schema_types=["Product"])
        for field in ("schema_types", "open_graph", "twitter", "checks", "canonical", "parse_errors", "final_url", "error"):
            current = record(url, schema_types=["Product"])
            del current[field]
            row = self.rows([previous], [current])[0]
            self.assertEqual(row["Review"], "Unknown")
            self.assertIn("Unknown fields: current." + field, row["Change"])
            self.assertNotIn("Lost Product", row["Change"])

    def test_missing_preview_tag_in_map_is_a_preview_change(self):
        url = "https://example.org/journal"
        previous = record(url, schema_types=["Article"])
        current = record(url, schema_types=["Article"], open_graph={})
        row = self.rows([previous], [current])[0]
        self.assertEqual(row["Review"], "Check")
        for key in ("og:image", "og:title", "og:type", "og:url"):
            self.assertIn("Lost " + key, row["Change"])
        current = record(url, schema_types=["Article"])
        del current["open_graph"]
        row = self.rows([previous], [current])[0]
        self.assertEqual(row["Review"], "Unknown")
        self.assertIn("current.open_graph", row["Change"])

    def test_preview_product_check_and_canonical_changes_are_reported(self):
        url = "https://example.org/cup"
        previous = record(url, schema_types=["Product", "Article"])
        previous["open_graph"] = {"title": "Old title", "image": url + "/old.png", "url": url, "type": "website"}
        previous["twitter"] = {"card": "summary"}
        previous["checks"] = ["old warning"]
        current = record(url, schema_types=["Article"], canonical="https://example.org/cup/new")
        current["open_graph"] = {"title": "New title", "url": url, "type": "website"}
        current["twitter"] = {"card": "summary_large_image", "image": url + "/card.png"}
        current["checks"] = ["new warning"]
        row = self.rows([previous], [current])[0]
        self.assertEqual(row["Review"], "Check")
        for expected in (
            "Lost Product",
            "Changed og:title",
            "Lost og:image",
            "Changed twitter:card",
            "Added twitter:image",
            "New check: new warning",
            "Cleared check: old warning",
            "Canonical changed",
        ):
            self.assertIn(expected, row["Change"])
        self.assertEqual((row["Previous"], row["Current"]), ("Article, Product", "Article"))

    def test_equal_exports_have_no_changes_in_any_order(self):
        rows = [record("https://example.org/b"), record("https://example.org/a", schema_types=["Article"])]
        result = self.rows(rows, list(reversed(rows)))
        self.assertEqual([row["Key"] for row in result], ["https://example.org/a", "https://example.org/b"])
        self.assertTrue(all(row["Review"] == "No change" for row in result))

    def test_missing_page_is_coverage_gap_not_removal(self):
        old, new, only = (record("https://example.org/" + name) for name in ("old", "new", "only"))
        rows = self.rows([old, only], [new, only])
        by_key = {row["Key"]: row for row in rows}
        self.assertEqual(by_key["https://example.org/only"]["Review"], "No change")
        self.assertEqual(by_key["https://example.org/old"]["Review"], "Check")
        self.assertEqual(by_key["https://example.org/old"]["Change"], "Absent from current export")
        self.assertIn("No removal or cancellation inferred", by_key["https://example.org/old"]["Next step"])
        self.assertEqual(by_key["https://example.org/new"]["Change"], "Only in current export")

    def test_duplicate_missing_and_invalid_urls_are_rejected(self):
        url = "https://example.org/a"
        duplicate = self.write("duplicate.json", [record(url), record(url)])
        valid = self.write("valid.json", [record(url)])
        with self.assertRaisesRegex(ValueError, "Duplicate url"):
            list(cli.compare(valid, duplicate))
        missing = self.write("missing.json", [record(url), {"url": ""}])
        with self.assertRaisesRegex(ValueError, "Row 2"):
            list(cli.compare(valid, missing))
        for bad in (
            "ftp://example.org/a",
            "https://user:pass@example.org/a",
            "https://example.org/a?q=1",
            "https://example.org/a#top",
            "https://example.org/a b",
            "",
            None,
        ):
            bad_record = record(url)
            bad_record["url"] = bad
            path = self.write("bad-url.json", [bad_record])
            with self.assertRaisesRegex(ValueError, "Row 1"):
                list(cli.compare(valid, path))
        for payload in ([], {"rows": [record(url)]}, [record(url), "text"]):
            path = self.write("bad-shape.json", payload)
            with self.assertRaises(ValueError):
                list(cli.compare(valid, path))

    def test_output_is_new_and_spreadsheet_safe(self):
        source = BASE / "examples" / "schema-before.json"
        destination = self.tmp / "review.csv"
        cli.run(source, source, destination)
        with self.assertRaises(FileExistsError):
            cli.run(source, source, destination)
        with destination.open(encoding="utf-8-sig", newline="") as handle:
            header = next(csv.reader(handle))
        self.assertEqual(header, cli.FIELDS)
        self.assertEqual(cli.safe(" =2+2"), "'=2+2")
        self.assertEqual(cli.safe("  @SUM(4)"), "'@SUM(4)")
        self.assertEqual(cli.safe("abc, def"), "abc, def")

    def test_cli_command_creates_a_fresh_review_file(self):
        output = self.tmp / "review.csv"
        command = [
            sys.executable,
            str(BASE / "python" / "schema_markup_compare.py"),
            str(BASE / "examples" / "schema-before.json"),
            str(BASE / "examples" / "schema-after.json"),
            str(output),
        ]
        first = subprocess.run(command, cwd=self.tmp, text=True, capture_output=True)
        self.assertEqual(first.returncode, 0, first.stderr)
        self.assertTrue(first.stdout.startswith("Wrote 5 review rows"))
        self.assertEqual(output.read_bytes(), (BASE / "examples" / "schema-review.csv").read_bytes())
        second = subprocess.run(command, cwd=self.tmp, text=True, capture_output=True)
        self.assertNotEqual(second.returncode, 0)
        self.assertIn("exists", second.stderr.lower())

    def test_docs_cover_actor_fields_and_literal_commands(self):
        expected_fields = {
            "input", "url", "final_url", "domain", "status_code", "json_ld_block_count",
            "schema_node_count", "schema_types", "schema_nodes", "parse_errors", "title",
            "meta_description", "canonical", "open_graph", "twitter", "microdata_items",
            "formats_found", "checks", "check_count", "error",
        }
        for name in ("schema-before.json", "schema-after.json"):
            rows = json.loads((BASE / "examples" / name).read_text(encoding="utf-8"))
            self.assertTrue(rows)
            for row in rows:
                self.assertEqual(set(row), expected_fields)
        fields_doc = (BASE / "schema" / "export-fields.md").read_text(encoding="utf-8")
        for field in expected_fields:
            self.assertIn("`" + field + "`", fields_doc)
        review_doc = (BASE / "schema" / "review-fields.md").read_text(encoding="utf-8")
        for column in cli.FIELDS:
            self.assertIn("`" + column + "`", review_doc)
        readme = (BASE / "README.md").read_text(encoding="utf-8")
        self.assertIn(
            "python3 python/schema_markup_compare.py examples/schema-before.json examples/schema-after.json review.csv",
            readme,
        )
        self.assertIn("python3 -m unittest discover -s tests -v", readme)
        self.assertIn("https://apify.com/benthepythondev/schema-markup-extractor", readme)
        self.assertNotIn("examples/schema-review.csv", readme.split("## Quick start")[1].split("```")[1])
        llms = (BASE / "llms.txt").read_text(encoding="utf-8")
        self.assertIn("https://apify.com/benthepythondev/schema-markup-extractor", llms)


if __name__ == "__main__":
    unittest.main()
