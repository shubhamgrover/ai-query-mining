import csv
import importlib.util
import os
import pathlib
import tempfile
import unittest

ROOT = pathlib.Path(__file__).resolve().parents[1]
SPEC = importlib.util.spec_from_file_location(
    "gsc_longtail", ROOT / "scripts" / "gsc_longtail.py"
)
gsc = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(gsc)


class FilterTests(unittest.TestCase):
    def test_word_filters_count_words(self):
        # every preset means "at least N words", which is what the method says
        def preset(name, query):
            return bool(gsc.resolve_filters([name])[0].search(query))

        four = "how do i run"
        five = "how do i run payroll"
        six = five + " today"
        seven = six + " please"
        eight = seven + " now"
        nine = " ".join(["word"] * 9)
        ten = " ".join(["word"] * 10)
        self.assertFalse(preset("words5", four))
        self.assertTrue(preset("words5", five))
        self.assertTrue(preset("words5", six))
        self.assertFalse(preset("words7", six))
        self.assertTrue(preset("words7", seven))
        self.assertFalse(preset("words8", seven))
        self.assertTrue(preset("words8", eight))
        self.assertFalse(preset("words10", nine))
        self.assertTrue(preset("words10", ten))

    def test_question_filter(self):
        pattern = gsc.resolve_filters(["question"])[0]
        self.assertTrue(pattern.search("How do i run payroll"))
        self.assertTrue(pattern.search("what is a p60"))
        self.assertFalse(pattern.search("payroll how to run"))
        self.assertFalse(pattern.search("whenever payroll runs"))

    def test_comparison_filter(self):
        pattern = gsc.resolve_filters(["comparison"])[0]
        self.assertTrue(pattern.search("payroll software vs accountant"))
        self.assertTrue(pattern.search("difference between paye and ni"))
        self.assertTrue(pattern.search("better alternative to a bureau"))
        self.assertFalse(pattern.search("how do i run payroll"))

    def test_raw_regex_passes_through(self):
        pattern = gsc.resolve_filters([r"(?i)^p60"])[0]
        self.assertTrue(pattern.search("P60 explained"))
        self.assertFalse(pattern.search("what is a p60"))

    def test_all_and_any(self):
        patterns = gsc.resolve_filters(["words7", "question"])
        long_question = "how do i run payroll for a limited company"
        long_statement = "payroll for a limited company with one director"
        self.assertTrue(gsc.matches(long_question, patterns, False))
        self.assertFalse(gsc.matches(long_statement, patterns, False))
        self.assertTrue(gsc.matches(long_statement, patterns, True))


class ParsingTests(unittest.TestCase):
    def test_ctr_from_ui_and_api(self):
        self.assertAlmostEqual(gsc.parse_ctr("3.36%"), 3.36)
        self.assertAlmostEqual(gsc.parse_ctr("0.0336"), 3.36)
        self.assertAlmostEqual(gsc.parse_ctr("12"), 12.0)
        self.assertAlmostEqual(gsc.parse_ctr(""), 0.0)

    def test_number_with_thousands_separator(self):
        self.assertAlmostEqual(gsc.parse_number("1,234"), 1234.0)

    def test_read_export_handles_bom_and_top_queries_header(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = os.path.join(tmp, "export.csv")
            with open(path, "w", encoding="utf-8-sig", newline="") as handle:
                writer = csv.writer(handle)
                writer.writerow(["Top queries", "Clicks", "Impressions", "CTR", "Position"])
                writer.writerow(["how do i run payroll for one director", "0", "1,204", "0.00%", "11.2"])
            rows = gsc.read_export(path)
        self.assertEqual(len(rows), 1)
        self.assertEqual(rows[0].query, "how do i run payroll for one director")
        self.assertEqual(rows[0].impressions, 1204.0)
        self.assertAlmostEqual(rows[0].ctr, 0.0)
        self.assertEqual(rows[0].words, 8)

    def test_normalise_url(self):
        self.assertEqual(
            gsc.normalise_url("https://www.Example.com/payroll/"),
            gsc.normalise_url("http://example.com/payroll"),
        )
        self.assertNotEqual(
            gsc.normalise_url("https://example.com/payroll/"),
            gsc.normalise_url("https://example.com/pricing/"),
        )


class SelectionTests(unittest.TestCase):
    def args(self, *extra):
        parser = gsc.build_parser()
        args = parser.parse_args(
            ["--from-csv", "x.csv"] + list(extra)
        )
        args.position_min, args.position_max = gsc.parse_range(args.position, (4.0, 20.0))
        brands = []
        for item in args.brand:
            brands.extend(item.split(","))
        args.brand = brands
        return args

    def row(self, query, impressions=100, clicks=0, ctr=0.0, position=10.0):
        return gsc.Row(query, impressions, clicks, ctr, position)

    def test_thresholds_drop_the_obvious_cases(self):
        rows = [
            self.row("how do i run payroll for a limited company"),          # kept
            self.row("how do i run payroll without an accountant", ctr=4.2),  # CTR too high
            self.row("how do i run payroll for two directors", position=2.1),  # already top 3
            self.row("how do i run payroll for a new starter", position=34.0),  # too far down
            self.row("how do i run payroll for a small team", impressions=4),  # too few impressions
            self.row("payroll", impressions=9000, position=1.1),               # short query
        ]
        kept = gsc.select(rows, gsc.resolve_filters(["words7"]), self.args())
        self.assertEqual(
            [r.query for r in kept], ["how do i run payroll for a limited company"]
        )

    def test_brand_exclusion(self):
        rows = [
            self.row("acme payroll vs brightpay"),
            self.row("how do i run payroll for a limited company"),
        ]
        kept = gsc.select(rows, gsc.resolve_filters(["words7"]), self.args("--brand", "acme"))
        self.assertEqual(len(kept), 1)
        self.assertTrue(kept[0].query.startswith("how do i"))

    def test_sorted_by_impressions(self):
        rows = [
            self.row("how do i run payroll for a limited company", impressions=20),
            self.row("what is the deadline for a paye payment", impressions=300),
        ]
        kept = gsc.select(rows, gsc.resolve_filters(["words7"]), self.args())
        self.assertEqual(kept[0].impressions, 300.0)


class OutputTests(unittest.TestCase):
    def test_tracker_row_has_fifteen_columns(self):
        row = gsc.Row("how do i run payroll for a limited company", 340, 0, 0.0, 12.4, "https://example.com/payroll/")
        tracker = row.as_tracker((120, 3), (260, 9))
        self.assertEqual(len(tracker), len(gsc.TRACKER_COLUMNS))
        self.assertEqual(len(gsc.TRACKER_COLUMNS), 15)
        self.assertEqual(tracker[0], "how do i run payroll for a limited company")
        self.assertEqual(tracker[2], "https://example.com/payroll/")
        self.assertEqual(tracker[5], "0.00%")
        self.assertEqual(tracker[7], "")  # AIO Presence stays a human field
        self.assertEqual(tracker[11], "120")
        self.assertEqual(tracker[12], "260")
        self.assertEqual(tracker[13], "3")
        self.assertEqual(tracker[14], "9")

    def test_tracker_row_without_ai_windows_leaves_them_blank(self):
        row = gsc.Row("how do i run payroll for a limited company", 340, 0, 0.0, 12.4)
        tracker = row.as_tracker()
        self.assertEqual(tracker[11:], ["", "", "", ""])

    def test_page_briefs_group_and_rank(self):
        rows = [
            gsc.Row("how do i run payroll for a limited company", 340, 0, 0.0, 12.4,
                    "https://example.com/payroll/limited-company"),
            gsc.Row("what happens if i miss the paye deadline", 96, 0, 0.0, 8.9,
                    "https://example.com/payroll/limited-company"),
            gsc.Row("how do i report a late payment to hmrc", 22, 0, 0.0, 5.5,
                    "https://example.com/payroll/deadlines"),
        ]
        briefs = gsc.page_briefs(rows)
        self.assertEqual(len(briefs), 2)
        self.assertEqual(briefs[0][0], "https://example.com/payroll/limited-company")
        self.assertEqual(briefs[0][1], "2")
        self.assertEqual(briefs[0][2], "436")
        self.assertEqual(briefs[0][5], "10.7")  # mean position across the cluster
        self.assertEqual(briefs[0][6:], ["", "", ""])  # the human columns
        self.assertEqual(len(briefs[0]), len(gsc.BRIEF_COLUMNS))
        self.assertEqual(briefs[1][0], "https://example.com/payroll/deadlines")

    def test_page_briefs_keep_unattributed_rows_visible(self):
        briefs = gsc.page_briefs(
            [gsc.Row("how do i run payroll for a limited company", 10, 0, 0.0, 9.0)]
        )
        self.assertEqual(briefs[0][0], "(page not attributed)")

    def test_template_header_matches_the_code(self):
        with open(ROOT / "templates" / "master-tracker.csv", encoding="utf-8") as handle:
            header = next(csv.reader(handle))
        self.assertEqual(header, gsc.TRACKER_COLUMNS)


class EndToEndTests(unittest.TestCase):
    def test_synthetic_export(self):
        with tempfile.TemporaryDirectory() as tmp:
            out = os.path.join(tmp, "longtail.csv")
            tracker = os.path.join(tmp, "tracker.csv")
            code = gsc.main(
                [
                    "--from-csv",
                    str(ROOT / "examples" / "synthetic" / "gsc-queries.csv"),
                    "--filter",
                    "words7",
                    "--brand",
                    "example payroll",
                    "--out",
                    out,
                    "--tracker-out",
                    tracker,
                    "--quiet",
                ]
            )
            self.assertEqual(code, 0)
            with open(out, encoding="utf-8", newline="") as handle:
                rows = list(csv.reader(handle))
            self.assertEqual(rows[0], gsc.LONGTAIL_COLUMNS)
            self.assertEqual(len(rows) - 1, 10)
            with open(tracker, encoding="utf-8", newline="") as handle:
                tracker_rows = list(csv.reader(handle))
            self.assertEqual(tracker_rows[0], gsc.TRACKER_COLUMNS)
            self.assertEqual(len(tracker_rows) - 1, 10)

    def test_csv_mode_rejects_the_brief(self):
        with self.assertRaises(SystemExit):
            gsc.main(
                [
                    "--from-csv",
                    str(ROOT / "examples" / "synthetic" / "gsc-queries.csv"),
                    "--brief-out",
                    "/tmp/brief.csv",
                    "--quiet",
                ]
            )

    def test_csv_mode_rejects_page_columns(self):
        with self.assertRaises(SystemExit):
            gsc.main(
                [
                    "--from-csv",
                    str(ROOT / "examples" / "synthetic" / "gsc-queries.csv"),
                    "--with-page",
                    "--quiet",
                ]
            )

    def test_api_mode_needs_a_token(self):
        saved = os.environ.pop("GSC_ACCESS_TOKEN", None)
        try:
            with self.assertRaises(SystemExit):
                gsc.main(["--site", "https://example.com/", "--quiet"])
        finally:
            if saved is not None:
                os.environ["GSC_ACCESS_TOKEN"] = saved


if __name__ == "__main__":
    unittest.main()
