# SearchReady

[![Tests](https://github.com/msaadatmustafa-tech/SearchReady/actions/workflows/tests.yml/badge.svg)](https://github.com/msaadatmustafa-tech/SearchReady/actions/workflows/tests.yml)
[![Python 3.10+](https://img.shields.io/badge/Python-3.10%2B-3776AB)](#quick-start)
[![MIT license](https://img.shields.io/badge/License-MIT-305a46)](LICENSE)
[![Latest release](https://img.shields.io/github/v/release/msaadatmustafa-tech/SearchReady)](https://github.com/msaadatmustafa-tech/SearchReady/releases/latest)

**SearchReady is an offline technical SEO audit and CI release gate for static HTML builds.** Catch broken internal links, missing anchors, accidental `noindex`, and metadata regressions before a deploy. Use a previous report to distinguish new findings from existing issues.

[**Try the interactive sample demo**](https://msaadatmustafa-tech.github.io/SearchReady/) · [Desktop screenshot](docs/screenshots/workspace.png) · [Mobile screenshot](docs/screenshots/workspace-mobile.png)

![SearchReady dashboard showing snapshot totals, severity filters and link findings](docs/screenshots/workspace.png)

## Quick start

Use Python 3.10 or newer. The CLI and local dashboard use the Python standard library.

```sh
git clone https://github.com/msaadatmustafa-tech/SearchReady.git
cd SearchReady
python dashboard.py
```

Open `http://127.0.0.1:8765` and select **Run sample**. On Windows, you can also launch `Start-Windows.bat`.


Select the folder your site generator produces, such as `dist`, `public` or `_site`. A prior JSON report is optional. Use severity and text filters to review findings, then export the complete report.

```sh
python release_audit.py path/to/build --fail-on never --output baseline.json
python release_audit.py path/to/build --baseline baseline.json --fail-on warning --output current.json
```

Keep the baseline outside generated output. The first command records an accepted snapshot. The second exits with code 1 when a new or escalated finding meets the selected threshold. Invalid input exits with code 2. The original `searchready.py` metadata CLI remains available.

## Checks and limits

| Area | Checks |
| --- | --- |
| Page metadata | Titles, descriptions, language, canonicals, robots directives, Open Graph and JSON-LD syntax |
| Internal navigation | Relative and root-relative HTML links, fragments, duplicate IDs and distinct inbound/outbound page counts |
| Content signals | Heading gaps, missing alt attributes, viewport, short text and identical normalized text |
| Release comparison | New, existing and resolved findings with severity escalation and stable evidence keys |

Workspace limits are 2,000 HTML documents, 30 MB of HTML and 100,000 distinct per-page link references. SearchReady reads UTF-8 HTML snapshots. CSS, JavaScript, HTTP headers, dynamic routes, response codes, and external crawl behavior are outside this model.

## Frequently asked questions

**Can SearchReady predict Google rankings or AI citations?** The report measures observable snapshot signals. Ranking, indexing, rich-result eligibility and citation decisions require separate evidence.

**Can I use it with an existing CI pipeline?** Run `release_audit.py` after your HTML build. Archive the JSON report or use a reviewed baseline to gate new regressions.

**Where does the HTML go?** A loopback server processes it on your computer. The hosted demo uses synthetic pages and has no upload control.

## Development

```sh
python -m unittest discover -s tests -v
python -m pip install -r requirements-dev.txt
python -m playwright install chromium
python tests/browser_smoke.py
python benchmark.py
```

See [architecture and alternatives](docs/ARCHITECTURE.md), [benchmark methodology and results](docs/BENCHMARKS.md), [contribution guidelines](CONTRIBUTING.md), and the [security policy](SECURITY.md).

Maintained by [Saadat Mustafa (Zari Khan)](https://github.com/msaadatmustafa-tech).
