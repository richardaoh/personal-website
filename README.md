# Richard A. Oh — personal website 

A custom static website. The initial implementation uses a small Python generator, HTML, CSS, and JavaScript. It can be hosted on any static host. No Node.js or Astro installation is required for this prototype.

## Preview immediately 

Extract the ZIP, open the `richardoh` folder in VS Code, and run in the integrated terminal:

```sh
python3 -m http.server 8000 --directory dist
```

Open `http://localhost:8000` in your browser. The generated website is already in `dist/`. No installation or LaTeX compilation is needed to preview. An internet connection is needed for MathJax's CDN and the Inter web font. General text falls back to Arial when Inter is unavailable. Stop the server with Ctrl+C.

## Edit general content

- `content/profile.json`: name, email, self-introduction, and optional Personal Interests text. Fill in `email` and `introduction` to display them (in that order beneath the name). Empty fields remain hidden.
- `content/current-studies.txt`: text for Current Studies; separate paragraphs with blank lines. The page starts empty.
- Personal Interests starts empty; the original photographs remain in `local-assets/` for future use (excluded from Git and web output).
- `content/projects.json`: publication-style project entries. Example structure: `[{"title":"Project title","subject":"Topology","date":"2026-12","status":"Ongoing","description":"Description","links":[{"label":"Project","url":"https://example.com"}]}]`.
- `content/resources.json`: bibliography entries by page and subject; `citation_html` is trusted author-provided HTML. The initial eight entries are migrated from Quarto, not independently bibliographically verified. The original BibTeX is preserved separately in `content/probabilistic-topology.bib`.
- `public/images/`: photographs. Web copies are resized, original ZIP remains unchanged.
- `public/assets/site.css`: styles; `public/assets/site.js`: interaction.

For editing and rebuilding:

```sh
python3 -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements.txt
python scripts/build.py
```

## Mathematical writing

The original template is preserved in `writings/template/`. The demonstration is in `writings/articles/template-demo/`. It is a technical sample, not an actual research publication. The demonstration corrects the undefined `amsthm` style `theorem` to `definition` for Black Box and adds example statements, references and a citation. The colors are extracted from TeX4ht output. Version 1.1 increases the web box borders from 1px to 2px without changing the LaTeX/PDF styling. `main.tex` is the authoritative content for both PDF and HTML; `article.json` stores web metadata and collapsibility preferences.

To create a new article, create a subfolder of `writings/articles/` containing `main.tex`, `references.bib` and `article.json` (copy the demo structure). Example metadata:

```json
{
  "publish": true,
  "title": "Article title",
  "status": "Work in progress",
  "subjects": ["Topology", "Probability"],
  "projects": ["Project name"],
  "description": "Short description",
  "collapse": {"proof": false, "Claim": true, "Example": true, "Black Box": false},
  "collapse_overrides": {"proof-1": true, "clm:label": false}
}
```

`true` means initially expanded, `false` means collapsed. Proofs can be overridden by their document order (e.g. `proof-1`); labeled claims, examples, and black boxes by their LaTeX label. Stable label anchors are extracted from TeX4ht auxiliary data where available. Proof indices may change after edits. Use trusted local source files only.

Install TeX Live with the template's packages, `latexmk`, `biber`, and `make4ht` (TeX4ht). On Ubuntu, packages such as `texlive-full`, `latexmk`, and `biber` provide the required tools; if you already have a full TeX Live installation, use that instead. To regenerate the mathematical outputs after source edits:

```sh
python scripts/build.py --compile
```

Without `--compile`, cached HTML/PDF files are reused, if present. Always use `--compile` after changing a LaTeX article. Build failures stop generation; inspect the terminal. Output goes to `dist/` and is recreated on every build.

## Prototype limits and testing

- PDF and TeX4ht compilation were exercised, all nine box colors extracted, sample theorem numbering compared with PDF text, and all generated local file links and fragment targets checked. JavaScript syntax checked.
- Browser automation was blocked by the execution environment's browser policy. Visual appearance, interactive behavior and browser-side MathJax need manual validation in your browser. No claim of browser testing is made.
- Current math typography uses locally available Latin Modern if installed, otherwise a serif fallback; the actual MathJax fonts are loaded from its CDN.
- Only a single-page sample is provided. Chapter splitting, robust cross-article LaTeX references, optional dependency graphs, complex TikZ and animations are future work. Reference previews and collapse controls are implemented but not yet browser-validated. Custom macro compatibility and numbering parity beyond this test document are not guaranteed.
- Astro and Pagefind were proposed earlier but the npm registry was unreachable. The prototype uses a custom Python builder and a simple client-side text search instead. A later move to Astro is possible but not necessary for preview.
- The resource subject groupings are initial editorial proposals. The research project and Mathematical Psychology pages are placeholders rather than invented content.
- Domain: richardaoh.com (registered by the owner). Hosting and DNS still require owner configuration. Keep the old site intact until the new one is verified.

## Deployment

The repository is public. The `writings/` tree and `local-assets/` are intentionally ignored by Git; back them up separately. The generated `dist/` output and general site source are tracked. Never add private material to `dist/`, `public/` or other tracked paths. Review `git status` and generated content before pushing.

On GitHub, set Settings → Pages → Source to GitHub Actions. Set the custom domain to `richardaoh.com` after verifying ownership in account-level Pages settings. Configure DNS and HTTPS as described in GitHub's custom-domain documentation. No CNAME file is needed for this custom Actions workflow.

The workflow deploys the committed `dist/` folder, not a fresh build on GitHub. Run `python scripts/build.py` locally before committing general changes, or `python scripts/build.py --compile` after changing published LaTeX articles. Article metadata must set `publish` to `true` to include a writing in the public build. Do not set this for drafts that should remain private.

To preview the demonstration locally, run `python scripts/build.py --include-demo`; before committing, always run `python scripts/build.py` again to remove the sample. The deployment workflow refuses output containing the demonstration or the unused personal photos. The default build includes only seven general pages until an article is explicitly marked for publication.

For ordinary updates:

```sh
python scripts/build.py
git add .
git status
git commit -m "Update website"
git push
```

The custom 404 page uses root-relative paths intended for the final custom domain. Other page links are relative, so the temporary GitHub project URL also supports the main pages.
