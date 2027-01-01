#!/usr/bin/env python3
"""Watch private LaTeX writings, rebuild saved notes, and reload the local preview."""

import argparse
import functools
import io
import json
import re
import subprocess
import sys
import threading
import time
import uuid
import webbrowser
from dataclasses import dataclass
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import urlsplit


ROOT = Path(__file__).resolve().parents[1]
WRITINGS = ROOT / "writings"
PREVIEW = WRITINGS / ".preview"
CACHE = WRITINGS / ".preview-cache"
BUILDER = ROOT / "scripts" / "build.py"

# Ignore artifacts produced by TeX or the website builder.
IGNORED_DIRS = {"generated", "__pycache__"}
IGNORED_SUFFIXES = {
    ".aux", ".log", ".toc", ".out", ".lof", ".lot", ".fls", ".blg",
    ".bbl", ".bcf", ".synctex", ".dvi", ".xdv", ".idx", ".ilg",
    ".ind", ".nav", ".snm", ".vrb", ".4ct", ".4tc", ".lg", ".tmp",
}
IGNORED_NAMES = {
    "main.pdf", "main.html", "main.css", "main.fdb_latexmk",
    "main.synctex.gz", "main.run.xml", "main.xref",
}


@dataclass(frozen=True)
class FileState:
    mtime_ns: int
    size: int
    article: str | None


def article_folders():
    # Ordinary expository and project writings share this directory.
    for folder in sorted((WRITINGS / "articles").glob("*")):
        if folder.name != "template-demo":
            if (folder / "main.tex").is_file() and (folder / "article.json").is_file():
                yield folder.name, folder

    # Math GRE writings are separate and always private.
    gre = WRITINGS / "resources" / "math-gre"
    for section in sorted(gre.glob("*")):
        if not section.is_dir() or section.name.startswith("."):
            continue
        for folder in sorted(section.glob("*")):
            if (folder / "main.tex").is_file() and (folder / "article.json").is_file():
                yield f"math-gre/{section.name}/{folder.name}", folder


def source_files(folder):
    for path in folder.rglob("*"):
        rel = path.relative_to(folder)
        if any(p.startswith(".") or p in IGNORED_DIRS for p in rel.parts):
            continue
        if path.name in IGNORED_NAMES or path.suffix.lower() in IGNORED_SUFFIXES:
            continue
        if path.name.endswith(("~", ".run.xml", ".synctex.gz", ".fdb_latexmk")):
            continue
        if path.is_file():
            yield path


def snapshot():
    result = {}

    def record(path, article=None):
        try:
            stat = path.stat()
        except (FileNotFoundError, NotADirectoryError):
            return  # An editor may temporarily replace a file during a save.
        if path.is_file():
            result[path] = FileState(stat.st_mtime_ns, stat.st_size, article)

    for key, folder in article_folders():
        for path in source_files(folder):
            record(path, key)

    # Also update the preview for changes to navigation, metadata, and styles.
    for folder in (ROOT / "content", ROOT / "public"):
        for path in source_files(folder):
            record(path)

    for path in (
        WRITINGS / "resources" / "math-gre.html",
        WRITINGS / "resources" / "math-gre" / "sections.json",
        BUILDER,
    ):
        if path.is_file():
            record(path)

    return result


def changed_articles(before, after):
    keys = set()
    for path in before.keys() | after.keys():
        old = before.get(path)
        new = after.get(path)
        if old != new:
            if old is not None and old.article is not None:
                keys.add(old.article)
            if new is not None and new.article is not None:
                keys.add(new.article)
    return keys


def stale_articles(files):
    last_source = {}
    for state in files.values():
        if state.article is not None:
            last_source[state.article] = max(
                state.mtime_ns, last_source.get(state.article, 0)
            )

    stale = set()
    for key, newest in last_source.items():
        cache = CACHE.joinpath(*key.split("/"))
        try:
            oldest_output = min(
                (cache / name).stat().st_mtime_ns
                for name in ("main.pdf", "main.html", "main.css", "main.aux")
            )
        except (FileNotFoundError, NotADirectoryError):
            stale.add(key)
            continue
        if newest > oldest_output:
            stale.add(key)
    return stale


def check_private_layout():
    if not BUILDER.is_file() or not WRITINGS.is_dir():
        raise RuntimeError("Run this helper from your existing website installation.")

    if (ROOT / ".git").exists():
        ignored = subprocess.run(
            ["git", "check-ignore", "-q", "writings/.preview/index.html"],
            cwd=ROOT,
        ).returncode == 0
        tracked = subprocess.check_output(
            ["git", "ls-files", "--", "writings/"], cwd=ROOT, text=True
        ).strip()
        if not ignored or tracked:
            raise RuntimeError("writings/ must be Git-ignored and untracked.")


def rebuild(article_keys):
    existing = {key for key, _ in article_folders()}
    selected = sorted(article_keys & existing)
    command = [sys.executable, str(BUILDER), "--private-preview"]
    for key in selected:
        command.extend(["--compile-article", key])
    if selected:
        print("Recompiling: " + ", ".join(selected), flush=True)
    else:
        print("Updating private preview from cached articles...", flush=True)
    try:
        result = subprocess.run(command, cwd=ROOT)
    except OSError as exc:
        print(f"Preview build could not start: {exc}", flush=True)
        return False

    if result.returncode != 0:
        print(
            "Build failed. The last successful preview is retained. "
            "Correct the source and save again.",
            flush=True,
        )
        return False
    return True


class ReloadState:
    def __init__(self):
        self.version = uuid.uuid4().hex

    def advance(self):
        self.version = uuid.uuid4().hex


class PreviewHandler(SimpleHTTPRequestHandler):
    def __init__(self, *args, state, **kwargs):
        self.state = state
        super().__init__(*args, directory=str(PREVIEW), **kwargs)

    def end_headers(self):
        self.send_header("Cache-Control", "no-store")
        super().end_headers()

    def bytes_response(self, data, content_type):
        self.send_response(200)
        self.send_header("Content-Type", content_type)
        self.send_header("Content-Length", str(len(data)))
        self.end_headers()
        return io.BytesIO(data)

    def send_head(self):
        url_path = urlsplit(self.path).path
        if url_path == "/__private_preview_version":
            return self.bytes_response(
                self.state.version.encode("ascii"),
                "text/plain; charset=utf-8",
            )

        path = Path(self.translate_path(self.path))
        if path.is_dir() and url_path.endswith("/"):
            path = path / "index.html"

        if path.suffix.lower() == ".html" and path.is_file():
            version = self.state.version
            try:
                data = path.read_bytes()
            except OSError:
                return super().send_head()

            script = (
                "<script>(() => {"
                f"const loadedVersion = {json.dumps(version)};"
                "setInterval(async () => {"
                "try {"
                "const response = await fetch('/__private_preview_version', "
                "{cache: 'no-store'});"
                "if (response.ok && (await response.text()) !== loadedVersion) "
                "window.location.reload();"
                "} catch (_) {}"
                "}, 1000);"
                "})();</script>"
            ).encode("utf-8")
            closing = data.lower().rfind(b"</body>")
            if closing >= 0:
                data = data[:closing] + script + data[closing:]
            else:
                data += script
            return self.bytes_response(data, "text/html; charset=utf-8")

        return super().send_head()

    def log_message(self, fmt, *args):
        # Avoid cluttering the terminal with reload polling requests.
        if urlsplit(self.path).path != "/__private_preview_version":
            super().log_message(fmt, *args)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "article", nargs="?",
        help="Optional article slug or math-gre/section/slug to force at startup.",
    )
    parser.add_argument("--port", type=int, default=8001)
    args = parser.parse_args()

    try:
        check_private_layout()
        existing = {key: folder for key, folder in article_folders()}
        selected = set()
        if args.article:
            if args.article not in existing:
                raise RuntimeError(f"Unknown article: {args.article}")
            selected.add(args.article)

        state = ReloadState()
        handler = functools.partial(PreviewHandler, state=state)
        server = ThreadingHTTPServer(("127.0.0.1", args.port), handler)
    except (OSError, RuntimeError, subprocess.CalledProcessError) as exc:
        print(f"Cannot start private preview: {exc}", file=sys.stderr)
        print("If port 8001 is already in use, stop the previous preview first.",
              file=sys.stderr)
        return 1

    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()

    print(f"Private preview: http://localhost:{args.port}/", flush=True)
    print("Watching Expository Notes, Projects, and Math GRE. Ctrl+C to stop.",
          flush=True)

    try:
        previous = snapshot()
        pending = selected | stale_articles(previous)
        if rebuild(pending):
            pending.clear()
            state.advance()
            print("Preview ready.", flush=True)
            webbrowser.open(f"http://localhost:{args.port}/", new=2)

        while True:
            time.sleep(0.5)
            current = snapshot()
            if current == previous:
                continue

            # Wait until saves have settled (including atomic editor saves).
            while True:
                time.sleep(0.6)
                settled = snapshot()
                if settled == current:
                    break
                current = settled

            pending |= changed_articles(previous, current)
            previous = current
            print("Saved changes detected.", flush=True)

            # Changes made during a build will be detected on the next pass.
            if rebuild(pending):
                pending.clear()
                state.advance()
                print("Preview updated; browser will refresh.", flush=True)

    except KeyboardInterrupt:
        print("\nPrivate preview stopped.", flush=True)
    finally:
        server.shutdown()
        server.server_close()
        thread.join(timeout=2)

    return 0


if __name__ == "__main__":
    sys.exit(main())
