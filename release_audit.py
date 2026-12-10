"""Audit an HTML snapshot and compare its findings against an earlier report."""

import argparse
from collections import Counter, defaultdict
import hashlib
from html.parser import HTMLParser
import json
import os
from pathlib import Path
import posixpath
from urllib.parse import unquote, urlsplit

from searchready import LEVELS, audit, write_report

MAX_PAGES = 2000
MAX_BYTES = 30_000_000
MAX_REFERENCES = 100_000
MAX_FINDINGS = 50_000
HTML_SUFFIXES = {".html", ".htm"}
HIDDEN = {"script", "style", "head", "template", "noscript", "svg", "textarea"}


class Snapshot(HTMLParser):
    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.links = set()
        self.ids = set()
        self.duplicates = set()
        self.headings = []
        self.hidden = []
        self.tokens = 0
        self.digest = hashlib.sha256()
        self.viewport = False

    def handle_starttag(self, tag, attrs):
        attrs = dict(attrs)
        if tag == "meta" and not any(item != "head" for item in self.hidden):
            if (attrs.get("name") or "").lower() == "viewport":
                self.viewport |= bool((attrs.get("content") or "").strip())
        if tag in HIDDEN:
            self.hidden.append(tag)
        if self.hidden:
            return
        element_id = attrs.get("id")
        if element_id:
            if element_id in self.ids:
                self.duplicates.add(element_id)
            self.ids.add(element_id)
        if tag == "a" and attrs.get("href"):
            self.links.add(attrs["href"].strip())
        if tag in {"h1", "h2", "h3", "h4", "h5", "h6"}:
            self.headings.append(int(tag[1]))

    def handle_startendtag(self, tag, attrs):
        self.handle_starttag(tag, attrs)
        self.handle_endtag(tag)

    def handle_endtag(self, tag):
        if self.hidden and tag == self.hidden[-1]:
            self.hidden.pop()

    def handle_data(self, value):
        if self.hidden:
            return
        words = value.casefold().split()
        self.tokens += len(words)
        if words:
            self.digest.update((" ".join(words) + " ").encode("utf-8"))


def baseline_severities(value):
    if value is None:
        return {}, {}
    if not isinstance(value, dict) or not isinstance(value.get("findings"), list):
        raise ValueError("Baseline must be a report with a findings array.")
    if len(value["findings"]) > MAX_FINDINGS:
        raise ValueError("Baseline contains too many findings.")
    version = value.get("schema_version")
    if version not in (None, 1, 2):
        raise ValueError("Unsupported baseline report version.")
    legacy = {}
    advanced = {}
    for finding in value["findings"]:
        if not isinstance(finding, dict):
            raise ValueError("Expected a baseline finding object.")
        path, rule, severity, detail = (finding.get(key) for key in ("path", "rule", "severity", "detail"))
        if not all(isinstance(item, str) and item for item in (path, rule, severity)):
            raise ValueError("Baseline findings require path, rule and severity.")
        level = LEVELS.get(severity, 0)
        if not level or (version and not isinstance(detail, str)):
            raise ValueError("Invalid baseline severity or evidence.")
        if version == 2:
            key = finding.get("key")
            if not isinstance(key, str):
                raise ValueError("Baseline finding is missing its evidence key.")
            advanced[(path, rule, key)] = level
        elif version == 1:
            advanced[(path, rule, detail)] = level
        else:
            legacy[(path, rule)] = level
    return legacy, advanced


def target_page(name, href, pages):
    try:
        value = urlsplit(href)
        path = unquote(value.path, errors="strict")
        fragment = unquote(value.fragment, errors="strict")
    except ValueError:
        return None, "", False
    if value.scheme or value.netloc or href.startswith("//"):
        return None, "", False
    if not path:
        return name, fragment, True
    resolved = posixpath.normpath(path.lstrip("/") if path.startswith("/") else
                                 posixpath.join(posixpath.dirname(name), path))
    if resolved == ".." or resolved.startswith("../"):
        return None, fragment, True
    if resolved == ".":
        return next((candidate for candidate in ("index.html", "index.htm") if candidate in pages), None), fragment, True
    candidates = [resolved]
    if path.endswith("/") or not posixpath.splitext(path)[1]:
        candidates += [resolved + "/index.html", resolved + "/index.htm", resolved + ".html", resolved + ".htm"]
    expected_html = path.endswith("/") or Path(path).suffix.lower() in HTML_SUFFIXES or not posixpath.splitext(path)[1]
    return next((candidate for candidate in candidates if candidate in pages), None), fragment, expected_html


def inspect(root, baseline=None, max_pages=MAX_PAGES):
    legacy, previous = baseline_severities(baseline)
    root = Path(root).resolve()
    if not root.is_dir():
        raise ValueError("Choose an existing snapshot directory.")
    files = []
    size = 0
    for directory, subdirs, names in os.walk(root):
        current = Path(directory)
        subdirs[:] = [name for name in subdirs if not (current / name).is_symlink()
                      and (current / name).resolve().parent == current]
        for filename in names:
            path = current / filename
            if path.suffix.lower() not in HTML_SUFFIXES or path.is_symlink() or not path.is_file():
                continue
            files.append(path)
            size += path.stat().st_size
            if len(files) > max_pages or size > MAX_BYTES:
                raise ValueError(f"Snapshot limit is {max_pages:,} pages and 30 MB of HTML.")
    if not files:
        raise ValueError("The snapshot has no .html or .htm files.")
    findings = audit(root)["findings"]
    for finding in findings:
        finding["key"] = ""
    pages = {}
    identical = defaultdict(list)
    references = 0

    def add(path, rule, severity, detail, key=""):
        if len(findings) >= MAX_FINDINGS:
            raise ValueError("Too many findings. Audit a smaller section.")
        findings.append(dict(path=path, rule=rule, severity=severity, detail=detail, key=key))

    for file in sorted(files):
        name = file.relative_to(root).as_posix()
        snapshot = Snapshot()
        try:
            snapshot.feed(file.read_text(encoding="utf-8-sig"))
            snapshot.close()
        except (UnicodeError, OSError, ValueError):
            continue
        pages[name] = snapshot
        references += len(snapshot.links)
        if references > MAX_REFERENCES:
            raise ValueError("Snapshot exceeds 100,000 distinct per-page link references.")
        if not snapshot.viewport:
            add(name, "missing-viewport", "warning", "Declare a mobile viewport.")
        if snapshot.headings.count(1) > 1:
            add(name, "multiple-h1", "info", "Review whether multiple main headings are intentional.")
        if any(b > a + 1 for a, b in zip(snapshot.headings, snapshot.headings[1:])):
            add(name, "heading-gap", "info", "Review heading hierarchy for accessibility.")
        for element_id in sorted(snapshot.duplicates):
            add(name, "duplicate-id", "warning", element_id, element_id)
        if snapshot.tokens < 30:
            add(name, "low-visible-text", "info", "Fewer than 30 text tokens outside common inert elements.")
        else:
            identical[snapshot.digest.hexdigest()].append(name)

    inbound = Counter()
    outbound = Counter()
    for name, snapshot in pages.items():
        targets = set()
        for href in sorted(snapshot.links):
            target, fragment, expected_html = target_page(name, href, pages)
            if target is None:
                if expected_html:
                    add(name, "unresolved-html-link", "warning", href, href)
                continue
            if target != name:
                targets.add(target)
            anchor = fragment.split(":~:", 1)[0]
            if anchor and anchor not in pages[target].ids:
                add(name, "unresolved-fragment", "warning", href, href)
        inbound.update(targets)
        outbound[name] = len(targets)
    for name in pages:
        if not inbound[name] and name not in {"index.html", "index.htm"}:
            add(name, "no-inbound-html-links", "info", "No links from other files in this snapshot.")
    for names in identical.values():
        if len(names) > 1:
            first = min(names)
            for name in names:
                add(name, "identical-visible-text", "warning", f"Shared across {len(names)} pages. First path: {first}.")

    matched_previous = set()
    matched_legacy = set()
    for finding in findings:
        path, rule, key = (finding[field] for field in ("path", "rule", "key"))
        identity = (path, rule, key)
        old_key = identity if identity in previous else (path, rule, finding["detail"])
        old = previous.get(old_key, legacy.get((path, rule), 0))
        finding["state"] = "new" if LEVELS[finding["severity"]] > old else "existing"
        if old_key in previous:
            matched_previous.add(old_key)
        if (path, rule) in legacy:
            matched_legacy.add((path, rule))
    findings.sort(key=lambda finding: (finding["path"], finding["rule"], finding["key"]))
    return {
        "schema_version": 2, "pages": len(files), "findings": findings,
        "summary": dict(Counter(finding["severity"] for finding in findings)),
        "new_count": sum(finding["state"] == "new" for finding in findings),
        "resolved_count": len(previous) - len(matched_previous) + len(legacy) - len(matched_legacy),
        "links": sum(outbound.values()),
        "page_metrics": [
            dict(path=name, visible_tokens=page.tokens, inbound_links=inbound[name], outbound_links=outbound[name])
            for name, page in sorted(pages.items())
        ],
    }


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("directory", type=Path)
    parser.add_argument("--baseline", type=Path)
    parser.add_argument("--output", type=Path)
    parser.add_argument("--fail-on", choices=["error", "warning", "never"], default="error")
    args = parser.parse_args(argv)
    try:
        if args.baseline and args.baseline.stat().st_size > 16_000_000:
            raise ValueError("Baseline exceeds 16 MB.")
        if args.baseline and args.output and args.baseline.resolve() == args.output.resolve():
            raise ValueError("Baseline and output must use separate paths.")
        baseline = json.loads(args.baseline.read_text(encoding="utf-8-sig")) if args.baseline else None
        report = inspect(args.directory, baseline)
        rendered = json.dumps(report, indent=2, ensure_ascii=True) + "\n"
        if args.output:
            write_report(args.output, rendered)
        else:
            print(rendered, end="")
    except (OSError, ValueError, RecursionError) as error:
        parser.error(str(error))
    threshold = LEVELS[args.fail_on]
    return int(bool(threshold) and any(
        finding["state"] == "new" and LEVELS[finding["severity"]] >= threshold for finding in report["findings"]
    ))


if __name__ == "__main__":
    raise SystemExit(main())
