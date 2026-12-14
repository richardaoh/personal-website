# Mathematical writing workflow — local extension for v1.3

Install by copying `scripts/writing.py` into `scripts/` in your existing local website. Do not replace your website directory, `content/`, `dist/`, or `.git/`. This extension does not change site styles or the GitHub Actions workflow. The original `writings/` directory must remain local and backed up; the public repository does not contain it.

## Setup

From the website root, use the same Python environment as the existing builder. On Ubuntu, if necessary:

```sh
python3 -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements.txt
```

Check dependencies: `python3 scripts/writing.py check`. A full TeX Live installation with the original template packages, latexmk, make4ht and biber is required. If those tools are missing, install only what is missing or use `sudo apt install texlive-full latexmk biber` for Ubuntu's full TeX setup (large download). No need to reinstall a working TeX Live installation.

## Authoring

```sh
python3 scripts/writing.py new finite-quotient-patterns --title 'Finite quotient patterns in 3-manifold groups' --subject Topology --subject Probability
```

Edit `writings/articles/finite-quotient-patterns/main.tex` in VS Code or another TeX editor. Put article-specific references in `references.bib`; edit `article.json` for website title, description, status, subjects, project classifications and collapse preferences. The initial title is copied to both LaTeX and metadata; if you rename it later, update both. New articles use your template preamble with the Black Box theorem style corrected to `definition`, a clean body, and an empty bibliography. Copy the colored-box examples from `writings/template/main.tex` as needed. Use relative paths for assets in the article folder. Do not place private images or other private files in a folder intended for publication: the existing converter copies supported image formats to the public article output even if not referenced. Use only trusted local LaTeX.

`collapse` controls initial visibility by kind (`true` = open, `false` = closed). `collapse_overrides` accepts proof indices such as `proof-1` or stable labeled environment IDs such as `clm:example`. Proof indices may change after edits. Leave `publish: false` for drafts; the publication command changes it automatically.

## Preview

```sh
python3 scripts/writing.py preview finite-quotient-patterns
python3 -m http.server 8001 --bind 127.0.0.1 --directory writings/.preview
```

Open http://localhost:8001/research/expository-notes/finite-quotient-patterns/ and check both the online article and PDF. The preview stays inside Git-ignored `writings/`. Keep the server bound to loopback. Use another terminal to rebuild and refresh the page after editing. MathJax and Inter use external CDNs as in v1.3. To test the existing demonstration instead, run `python3 scripts/writing.py preview template-demo` and visit its corresponding URL. Do not use the older `build.py --include-demo` for previewing drafts, as it writes into `dist/`.

## Publish

```sh
python3 scripts/writing.py publish finite-quotient-patterns
```

This rebuilds the selected article, uses existing cached mathematical output for other already-published articles, updates the selected article's cache and metadata, rebuilds the site/search index and replaces `dist/` after successful generation. It does not push. General site content and other published articles' metadata are read from your current local files, so review all generated changes. Keep the private source and generated cache backed up. Do not build concurrently in two terminals. To edit an already-published article, use preview and publish again. Avoid running `build.py --compile` if you have unpublished edits to other already-published articles; it recompiles them too.

Review `dist/` and compare PDF and HTML, numbering, citations and links. Then:

```sh
git add -- dist scripts/writing.py
git status
git diff --cached --stat
git commit -m 'Publish mathematical article'
git push
```

Stage other intended general-content changes separately if needed. Never force-add `writings/`. GitHub Actions deploys committed `dist/`; prior live content remains until a successful push and deployment. A public repository does not keep previously committed output private even if you later remove it.

## Limits

This helper automates the existing v1.3 converter; it does not add cross-article LaTeX references, chapter splitting, automatic numbering equivalence checks, or new TikZ/animation support. Browser behavior still needs manual verification. On compilation errors, the existing builder may suppress latexmk stdout; compile `main.tex` directly with latexmk from its folder to inspect diagnostics. Successful conversion alone does not guarantee correct rendering. No changes to the original website or live GitHub deployment were made while testing this extension.
