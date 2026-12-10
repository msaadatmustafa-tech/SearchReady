"""Deterministic synthetic input benchmark. Run from the repository root."""

import json
import platform
from statistics import median
from time import perf_counter


def timed(function):
    elapsed = []
    for _ in range(3):
        start = perf_counter()
        report = function()
        elapsed.append(perf_counter() - start)
    return report, dict(samples=[round(value, 4) for value in elapsed], median=round(median(elapsed), 4))


from pathlib import Path
from tempfile import TemporaryDirectory
from release_audit import inspect

def dataset(count):
    context = TemporaryDirectory()
    root = Path(context.name)
    for index in range(count):
        links = "".join(
            f'<a href="{(index + offset) % count:04}.html#details">Read section</a>'
            for offset in range(1, 9)
        )
        (root / f"{index:04}.html").write_text(
            f'<html lang="en"><head><title>Page {index}</title><meta name="viewport" content="width=device-width">'
            f'<meta name="description" content="Reference for page {index}">'
            f'<link rel="canonical" href="https://example.org/{index:04}.html"></head>'
            f'<body><h1 id="details">Page {index}</h1>{links}<p>'
            + ("Example documentation describing general domain concepts. " * 24) + "</p></body></html>",
            encoding="utf-8",
        )
    return context, root

def measure():
    results = []
    for count in (200, 1000, 2000):
        context, root = dataset(count)
        with context:
            report, times = timed(lambda: inspect(root))
            assert report["pages"] == count and report["links"] == count * 8
            results.append(dict(pages=count, links=report["links"],
                                input_bytes=sum(path.stat().st_size for path in root.iterdir()),
                                report_bytes=len(json.dumps(report).encode()), seconds=times))
    return results


if __name__ == "__main__":
    print(json.dumps({"system": platform.platform(), "python": platform.python_version(),
                      "workloads": measure()}, indent=2))
