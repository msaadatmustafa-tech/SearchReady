"""Build the static demonstration from the exact Python analysis engine."""

import argparse
import json
from pathlib import Path
import shutil

from dashboard import ROOT, sample

URL = "https://msaadatmustafa-tech.github.io/SearchReady/"


def build(output):
    output.mkdir(parents=True, exist_ok=True)
    for name in ("app.js", "style.css"):
        shutil.copyfile(ROOT / "ui" / name, output / name)
    html = (ROOT / "ui" / "index.html").read_text(encoding="utf-8")
    html = html.replace('<html lang="en"', '<html lang="en" data-mode="sample"', 1)
    html = html.replace("</head>", f'<link rel="canonical" href="{URL}">\n<meta property="og:url" content="{URL}">\n</head>')
    (output / "index.html").write_text(html, encoding="utf-8")
    reports = {"demo.json": sample({})}
    for name, report in reports.items():
        (output / name).write_text(json.dumps(report, ensure_ascii=True), encoding="utf-8")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("output", type=Path)
    build(parser.parse_args().output)
