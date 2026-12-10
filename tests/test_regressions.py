import contextlib
import io
import json
import tempfile
import unittest
from pathlib import Path

from searchready import audit, main


class RegressionTests(unittest.TestCase):
    def test_baseline_escalation_and_output_protection(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            page = root / "index.HTM"
            page.write_text("<html></html>", encoding="utf-8")
            baseline = root / "baseline.json"
            baseline.write_text(json.dumps({"findings": [
                {"path": page.name, "rule": "missing-title", "severity": "warning"}
            ]}), encoding="utf-8")
            original = baseline.read_bytes()
            with contextlib.redirect_stdout(io.StringIO()) as report:
                self.assertEqual(main([str(root), "--baseline", str(baseline)]), 1)
            self.assertEqual(json.loads(report.getvalue())["pages"], 1)
            for output in (baseline, page):
                with contextlib.redirect_stderr(io.StringIO()), self.assertRaises(SystemExit) as error:
                    main([str(root), "--baseline", str(baseline), "--output", str(output)])
                self.assertEqual(error.exception.code, 2)
            self.assertEqual(baseline.read_bytes(), original)
            self.assertEqual(page.read_text(encoding="utf-8"), "<html></html>")

    def test_hidden_markup_and_invalid_metadata(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            (root / "index.html").write_text(
                '<svg><title>Icon</title></svg><template><h1>Hidden</h1></template>'
                '<meta property="og:title" content=" "><meta property="og:description" content=" ">'
                '<link rel="canonical" href="https://example.org:bad/page#fragment">'
                '<script type="application/ld+json">{"value":NaN}</script>',
                encoding="utf-8",
            )
            rules = {finding["rule"] for finding in audit(root)["findings"]}
            self.assertTrue({
                "missing-title", "missing-h1", "social-preview",
                "canonical-not-absolute", "invalid-jsonld",
            }.issubset(rules))
