# Contributing to SearchReady

Discuss changes to the report schema, data model or CLI exit codes before opening a pull request. Provide a reproducible example with synthetic data. For rule changes, describe the evidence, likely false positives and expected severity.

Run `python -m unittest discover -s tests -v`. When changing the dashboard, run `python tests/browser_smoke.py` after installing the development requirements and Chromium. Keep the standard-library runtime dependency boundary and stable CLI entry points.

Use GitHub Issues for bugs and feature requests. Use private reporting for vulnerabilities. See [SECURITY.md](SECURITY.md).
