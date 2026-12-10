# SearchReady

[![Tests](https://github.com/msaadatmustafa-tech/SearchReady/actions/workflows/tests.yml/badge.svg)](https://github.com/msaadatmustafa-tech/SearchReady/actions/workflows/tests.yml) [![Python 3.10+](https://img.shields.io/badge/python-3.10%2B-3776AB)](#quick-start) [![MIT license](https://img.shields.io/badge/license-MIT-green)](LICENSE)

**Offline technical SEO checks for static HTML builds.** Run SearchReady after your site build to catch broken metadata, invalid JSON-LD, and accidental `noindex` directives before deployment. Save a baseline to gate new regressions while you fix older findings over time.

## Quick start

Install Python 3.10 or later and run these commands from the repository root. Windows users can substitute `py` for `python`. The tool uses Python’s standard library and reads local files only.

```sh
python searchready.py examples --fail-on warning
python searchready.py path/to/build --fail-on never --output baseline.json
python searchready.py path/to/build --baseline baseline.json --fail-on warning --output report.json
```

The included example prints this JSON:

```json
{
  "pages": 1,
  "findings": [],
  "new_findings": 0
}
```

| Exit code | Meaning |
| --- | --- |
| 0 | The selected gate passed |
| 1 | A new or escalated finding reached the gate threshold |
| 2 | Invalid arguments, empty build, or report I/O failure |

Each finding includes its relative path, rule, severity and suggested remediation. A baseline matches paths and rules and compares severity. Changes in finding details at the same severity stay within the baseline. Review `read-error` findings before adopting a baseline.

## What it checks

- Missing, multiple or duplicate page titles and descriptions.
- Missing document language, top-level headings and image alt attributes.
- Canonical link count and basic absolute HTTP(S) URL validity.
- Robots and Googlebot `noindex` or `none` directives.
- JSON-LD syntax and missing Open Graph metadata.

SearchReady reads UTF-8 `.html` and `.htm` files and skips symlinks. It is designed for generated or exported HTML. Browser-rendered content, robots.txt, response headers, page speed, schema.org vocabulary, indexing eligibility and search or AI rankings require separate checks.

## Development

```sh
python -m unittest discover -s tests -v
```

See [Contributing](CONTRIBUTING.md) and [Security](SECURITY.md). Maintained by [Saadat Mustafa (Zari Khan)](https://github.com/msaadatmustafa-tech).
