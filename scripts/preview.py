from pathlib import Path
import os
import sys
import subprocess
from livereload import Server

ROOT = Path(__file__).resolve().parent.parent
os.chdir(ROOT)


def rebuild():
    subprocess.run(
        [sys.executable, "scripts/build.py"],
        check=True
    )


rebuild()

server = Server()

server.watch("content/", rebuild)
server.watch("public/", rebuild)
server.watch("scripts/build.py", rebuild)

server.serve(
    root="dist",
    host="127.0.0.1",
    port=8000,
    open_url_delay=1
)