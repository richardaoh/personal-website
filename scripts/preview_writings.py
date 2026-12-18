from pathlib import Path
import os
import sys
import subprocess

from livereload import Server

ROOT = Path(__file__).resolve().parent.parent

ARTICLES = ROOT / "writings" / "articles"

PREVIEW = ROOT / "writings" / ".preview"

os.chdir(ROOT)


# Identify all mathematical articles.

articles = [
    folder
    for folder in sorted(ARTICLES.iterdir())
    if folder.is_dir()
    and (folder / "main.tex").is_file()
    and (folder / "article.json").is_file()
    and folder.name != "template-demo"
]


# Compile the private website.

def rebuild(article=None, compile_all=False):

    command = [
        sys.executable,
        str(ROOT / "scripts" / "build.py"),
        "--private-preview"
    ]

    if compile_all:

        command.append("--compile")

        print("\nCompiling all mathematical articles...\n")

    elif article is not None:

        command.extend([
            "--compile-article",
            article
        ])

        print(f"\nRecompiling {article}...\n")

    result = subprocess.run(command, cwd=ROOT)

    if result.returncode == 0:

        print("\nCompilation successful.\n")

        return True

    else:

        print("\nCompilation failed. Check the errors above.\n")

        return False


# Compile all articles when launching.

if not rebuild(compile_all=True):
    raise SystemExit("Initial compilation failed.")


# Monitor the source files of every article.

server = Server()

for folder in articles:

    slug = folder.name

    callback = lambda slug=slug: rebuild(article=slug)

    server.watch(str(folder / "main.tex"), callback)

    server.watch(str(folder / "*.bib"), callback)

    server.watch(str(folder / "article.json"), callback)

    print(f"Watching: {slug}")


# Monitor the website's design files.

server.watch("public/", lambda: rebuild())


# Launch the private website.

server.serve(
    root=str(PREVIEW),
    host="127.0.0.1",
    port=8001,
    open_url_delay=1
)