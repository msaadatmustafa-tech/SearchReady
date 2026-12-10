"""Open the SearchReady snapshot workspace on the local machine."""

from pathlib import Path, PurePosixPath
from tempfile import TemporaryDirectory

from local_server import LocalServer, serve
from release_audit import HTML_SUFFIXES, MAX_BYTES, MAX_PAGES, inspect

ROOT = Path(__file__).resolve().parent
PORT = 8765
HTTP_LIMIT = 64_000_000
WINDOWS_DEVICES = {"CON", "PRN", "AUX", "NUL"} | {
    f"{prefix}{digit}" for prefix in ("COM", "LPT") for digit in "123456789¹²³"
}


def run(payload):
    files = payload.get("files")
    if not isinstance(files, list) or not 1 <= len(files) <= MAX_PAGES:
        raise ValueError(f"Choose 1–{MAX_PAGES:,} HTML files.")
    seen = set()
    folders = set()
    total = 0
    items = []
    for item in files:
        if not isinstance(item, dict):
            raise ValueError("Invalid file entry.")
        raw, html = item.get("path"), item.get("html")
        if not isinstance(raw, str) or not isinstance(html, str):
            raise ValueError("Each HTML file needs a path and text.")
        path = PurePosixPath(raw)
        if (path.as_posix() != raw or path.is_absolute() or len(raw) > 350
                or path.suffix.lower() not in HTML_SUFFIXES
                or any(part == ".." or len(part) > 130 or part.endswith((" ", "."))
                       or part.split(".")[0].upper() in WINDOWS_DEVICES
                       or any(ord(char) < 32 or char in '<>:"\\|?*' for char in part)
                       for part in path.parts)):
            raise ValueError("Invalid snapshot path.")
        key = raw.casefold()
        parents = {parent.as_posix().casefold() for parent in path.parents}
        if key in seen or key in folders or seen.intersection(parents):
            raise ValueError("Duplicate or conflicting snapshot path.")
        seen.add(key)
        folders.update(parents)
        encoded = html.encode("utf-8")
        total += len(encoded)
        if total > MAX_BYTES:
            raise ValueError("Snapshot exceeds 30 MB of HTML.")
        items.append((path.parts, encoded))
    with TemporaryDirectory(prefix="searchready-") as folder:
        root = Path(folder)
        for parts, contents in items:
            destination = root.joinpath(*parts)
            destination.parent.mkdir(parents=True, exist_ok=True)
            destination.write_bytes(contents)
        return inspect(root, payload.get("baseline"))


def sample(payload):
    return inspect(ROOT / "examples" / "demo")


def create_server(port=PORT):
    return LocalServer(port, run, sample, HTTP_LIMIT, ROOT / "ui")


if __name__ == "__main__":
    serve(__doc__, PORT, run, sample, HTTP_LIMIT, ROOT / "ui")
