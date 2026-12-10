"""Audit built HTML for common search and metadata regressions."""

import argparse
import json
import os
import re
import sys
from collections import defaultdict
from html.parser import HTMLParser
from pathlib import Path
from tempfile import NamedTemporaryFile
from urllib.parse import urlsplit


LEVELS = {"never": 0, "info": 1, "warning": 2, "error": 3}


def normalized(value):
    return " ".join(value.split())


def absolute_canonical(value):
    value = value.strip()
    if any(char.isspace() or ord(char) < 32 or char == "\\" for char in value):
        return False
    try:
        url = urlsplit(value)
        return (
            url.scheme in {"http", "https"}
            and bool(url.hostname)
            and url.username is None
            and "#" not in value
            and (url.port is None or url.port > 0)
        )
    except ValueError:
        return False


def reject_constant(value):
    raise ValueError(f"Non-JSON constant: {value}")


class Page(HTMLParser):
    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.titles = []
        self.meta = defaultdict(list)
        self.canonicals = []
        self.headings = 0
        self.images_without_alt = 0
        self.lang = ""
        self.valid_schema = 0
        self.bad_schema = 0
        self.title = None
        self.schema = None
        self.in_template = 0
        self.in_svg = 0

    def handle_starttag(self, tag, attrs):
        if tag == "template":
            self.in_template += 1
        if self.in_template:
            return
        if tag == "svg":
            self.in_svg += 1
        if self.in_svg:
            return
        attrs = dict(attrs)
        if tag == "html":
            self.lang = attrs.get("lang") or ""
        elif tag == "title":
            self.title = []
        elif tag == "h1":
            self.headings += 1
        elif tag == "img" and "alt" not in attrs:
            self.images_without_alt += 1
        elif tag == "meta":
            key = (attrs.get("name") or attrs.get("property") or "").strip().lower()
            if key:
                self.meta[key].append(attrs.get("content") or "")
        elif tag == "link" and "canonical" in (attrs.get("rel") or "").lower().split():
            self.canonicals.append(attrs.get("href") or "")
        elif tag == "script" and (attrs.get("type") or "").partition(";")[0].strip().lower() == "application/ld+json":
            self.schema = []

    def handle_data(self, data):
        if self.title is not None:
            self.title.append(data)
        if self.schema is not None:
            self.schema.append(data)

    def handle_endtag(self, tag):
        if self.in_template:
            if tag == "template":
                self.in_template -= 1
            return
        if self.in_svg:
            if tag == "svg":
                self.in_svg -= 1
            return
        if tag == "title" and self.title is not None:
            self.titles.append(normalized("".join(self.title)))
            self.title = None
        if tag == "script" and self.schema is not None:
            try:
                value = json.loads("".join(self.schema), parse_constant=reject_constant)
                if not isinstance(value, (dict, list)):
                    raise ValueError("Expected an object or array")
            except (ValueError, RecursionError):
                self.bad_schema += 1
            else:
                self.valid_schema += 1
            self.schema = None

    def close(self):
        super().close()
        if self.schema is not None:
            self.bad_schema += 1


def audit(root):
    root = Path(root).resolve()
    findings = []
    titles = defaultdict(list)
    descriptions = defaultdict(list)
    pages = 0

    def add(path, rule, severity, detail):
        findings.append(dict(path=path, rule=rule, severity=severity, detail=detail))

    def report_walk_error(error):
        path = Path(error.filename).relative_to(root).as_posix()
        add(path, "read-error", "error", error.strerror)

    for directory, subdirectories, files in os.walk(root, onerror=report_walk_error):
        current = Path(directory)
        subdirectories[:] = [
            name for name in subdirectories
            if not (current / name).is_symlink() and (current / name).resolve().parent == current
        ]
        for filename in files:
            file = current / filename
            if file.suffix.lower() not in {".html", ".htm"} or file.is_symlink():
                continue
            name = file.relative_to(root).as_posix()
            if not file.is_file() or file.resolve().parent != current:
                continue
            pages += 1
            page = Page()
            try:
                page.feed(file.read_text(encoding="utf-8-sig"))
                page.close()
            except (OSError, UnicodeError, ValueError) as exc:
                add(name, "read-error", "error", str(exc))
                continue

            title = next((title for title in page.titles if title), "")
            description = next((normalized(value) for value in page.meta["description"] if value.strip()), "")
            if not title:
                add(name, "missing-title", "error", "Set a descriptive title.")
            else:
                titles[title.casefold()].append(name)
            if len(page.titles) > 1:
                add(name, "multiple-titles", "warning", "Keep one document title.")
            if not description:
                add(name, "missing-description", "warning", "Add a unique meta description.")
            else:
                descriptions[description.casefold()].append(name)
            if len(page.meta["description"]) > 1:
                add(name, "multiple-descriptions", "warning", "Keep one description.")
            if not page.lang.strip():
                add(name, "missing-lang", "warning", "Declare the document language.")
            if not page.headings:
                add(name, "missing-h1", "warning", "Use a clear main heading.")
            if page.images_without_alt:
                add(name, "missing-alt", "warning", f'{page.images_without_alt} image(s) lack alt. Decorative images may use alt="".')
            if len(page.canonicals) != 1:
                add(name, "canonical-count", "warning", f"Expected one canonical, found {len(page.canonicals)}.")
            elif not absolute_canonical(page.canonicals[0]):
                add(name, "canonical-not-absolute", "warning", "Use an absolute HTTP(S) canonical URL without credentials or a fragment.")
            robots = ",".join(page.meta["robots"] + page.meta["googlebot"]).lower()
            if {"noindex", "none"}.intersection(re.split(r"[\s,]+", robots)):
                add(name, "noindex", "warning", "Indexing is disabled. Confirm this is intentional.")
            if page.bad_schema:
                add(name, "invalid-jsonld", "error", f"{page.bad_schema} malformed JSON-LD block(s).")
            if not page.valid_schema and not page.bad_schema:
                add(name, "no-jsonld", "info", "Consider relevant structured data if appropriate.")
            if not all(any(value.strip() for value in page.meta[key]) for key in ("og:title", "og:description")):
                add(name, "social-preview", "info", "Consider Open Graph metadata for sharing.")

    for rule, groups in (("duplicate-title", titles), ("duplicate-description", descriptions)):
        for paths in groups.values():
            if len(paths) > 1:
                first = min(paths)
                for path in paths:
                    add(path, rule, "warning", f"Shared across {len(paths)} pages. First path: {first}.")
    findings.sort(key=lambda finding: (finding["path"], finding["rule"]))
    return {"pages": pages, "findings": findings}


def load_baseline(path):
    report = json.loads(path.read_text(encoding="utf-8-sig"))
    if not isinstance(report, dict) or not isinstance(report.get("findings"), list):
        raise ValueError("expected a report with a findings array")
    baseline = {}
    for finding in report["findings"]:
        if not isinstance(finding, dict):
            raise ValueError("expected a finding object")
        if not all(isinstance(finding.get(key), str) and finding[key] for key in ("path", "rule", "severity")):
            raise ValueError("each finding requires a path, rule and severity")
        severity = LEVELS.get(finding["severity"], 0)
        if not severity:
            raise ValueError("unknown baseline severity")
        key = (finding["path"], finding["rule"])
        baseline[key] = max(severity, baseline.get(key, 0))
    return baseline


def write_report(path, report):
    if path.suffix.lower() != ".json" or path.is_symlink():
        raise ValueError("output must be a .json file and cannot be a symbolic link")
    temporary_path = None
    try:
        with NamedTemporaryFile(mode="w", encoding="utf-8", dir=path.parent, delete=False) as output:
            temporary_path = Path(output.name)
            output.write(report)
        temporary_path.replace(path)
    finally:
        if temporary_path:
            temporary_path.unlink(missing_ok=True)


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("directory", type=Path)
    parser.add_argument("--output", type=Path, help="Write the report to a .json file")
    parser.add_argument("--fail-on", choices=["error", "warning", "never"], default="error")
    parser.add_argument("--baseline", type=Path, help="Only gate findings absent or less severe in an earlier report")
    args = parser.parse_args(argv)
    if not args.directory.is_dir():
        parser.error("directory must exist")
    try:
        baseline = load_baseline(args.baseline) if args.baseline else {}
        if args.baseline and args.output and args.baseline.resolve() == args.output.resolve():
            raise ValueError("baseline and output must use separate paths")
        report = audit(args.directory)
        if not report["pages"] and not report["findings"]:
            raise ValueError("no HTML files found")
        new = [
            finding for finding in report["findings"]
            if LEVELS[finding["severity"]] > baseline.get((finding["path"], finding["rule"]), 0)
        ]
        report["new_findings"] = len(new)
        rendered = json.dumps(report, indent=2, ensure_ascii=True) + "\n"
        if args.output:
            write_report(args.output, rendered)
        else:
            sys.stdout.write(rendered)
    except (OSError, ValueError, RecursionError) as exc:
        parser.error(str(exc))
    threshold = LEVELS[args.fail_on]
    return int(bool(threshold) and any(LEVELS[finding["severity"]] >= threshold for finding in new))


if __name__ == "__main__":
    sys.exit(main())
