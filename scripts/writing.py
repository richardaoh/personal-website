#!/usr/bin/env python3
"""Local writing workflow for the v1.3 website. Never pushes to GitHub."""
import argparse, importlib.util, json, re, shutil, subprocess, sys, tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
WRITINGS = ROOT / 'writings'
ARTICLES = WRITINGS / 'articles'
PREVIEW = WRITINGS / '.preview'
NEEDED = ('main.html', 'main.css', 'main.pdf', 'main.aux')
DEMO = 'template-demo'

def load(p): return json.loads(p.read_text(encoding='utf-8'))
def save(p, data): p.write_text(json.dumps(data, ensure_ascii=False, indent=2)+'\n', encoding='utf-8')
def check_layout():
    for p in ('scripts/build.py', 'content/profile.json', 'public', 'writings/template/main.tex'):
        if not (ROOT/p).exists(): raise RuntimeError(f'Missing {p}. Use the original v1.3 local folder, not a GitHub-only clone.')
def check_tools():
    missing = [x for x in ('latexmk','make4ht','biber','pdflatex') if not shutil.which(x)]
    if missing: raise RuntimeError('Missing TeX tools: '+', '.join(missing))
    if importlib.util.find_spec('bs4') is None: raise RuntimeError('Missing BeautifulSoup; activate the website virtual environment and install requirements.txt.')
    print('Found latexmk, make4ht, biber, pdflatex and BeautifulSoup.', flush=True)
def slug_check(slug):
    if not re.fullmatch(r'[a-z0-9]+(?:-[a-z0-9]+)*',slug): raise RuntimeError('Use lowercase letters, digits and hyphens for the slug.')
def tex_escape(s):
    special={'\\':r'\textbackslash{}','{':r'\{','}':r'\}','$':r'\$','&':r'\&','#':r'\#','_':r'\_','%':r'\%','~':r'\textasciitilde{}','^':r'\textasciicircum{}'}
    return ''.join(special.get(c,c) for c in s)
def new(args):
    slug_check(args.slug)
    if args.gre_section:
        slug_check(args.gre_section)
        gre_root = WRITINGS / 'resources' / 'math-gre'
        sections = load(gre_root / 'sections.json')

        if args.gre_section not in sections:
            raise RuntimeError(
                f'Unknown Math GRE section: {args.gre_section}'
            )

        folder = gre_root / args.gre_section / args.slug
    else:
        folder = ARTICLES / args.slug
    if args.slug==DEMO or folder.exists(): raise RuntimeError('Article already exists or is reserved.')
    source=(WRITINGS/'template/main.tex').read_text(encoding='utf-8')
    preamble=source.split('%%% --- Start of the title --- %%%',1)[0]
    if preamble==source: raise RuntimeError('Template title marker missing; refusing to rewrite your template.')
    preamble=preamble.replace(r'\theoremstyle{theorem}',r'\theoremstyle{definition}')
    starter=preamble+'\\title{'+tex_escape(args.title)+'}\n'+r'''\author{Richard A. Oh}
\date{\today}

\begin{document}
\maketitle
\tableofcontents

\section{Introduction}

% Write here. See writings/template/main.tex for colored box examples.

\printbibliography
\end{document}
'''
    folder.mkdir(parents=True)
    (folder/'main.tex').write_text(starter,encoding='utf-8')
    (folder/'references.bib').write_text('',encoding='utf-8')
    save(folder/'article.json',{'title':args.title,'status':'Work in progress','subjects':args.subject,'projects':args.project,'description':'','publish':False,'collapse':{'proof':False,'Claim':True,'Example':True,'Black Box':False},'collapse_overrides':{}})
    print('Created private draft:',folder.relative_to(ROOT))
def swap(src,dest,backup):
    if dest.exists(): dest.rename(backup)
    try: src.rename(dest)
    except BaseException:
        if backup.exists(): backup.rename(dest)
        raise

def build(slug,publish):
    slug_check(slug)
    if publish and slug==DEMO: raise RuntimeError('The template demonstration is local only.')
    selected=ARTICLES/slug
    if not all((selected/f).is_file() for f in ('main.tex','article.json')): raise RuntimeError('Article not found: '+slug)
    check_tools()
    # Confirm local sources are excluded in the user's existing Git repository.
    if (ROOT/'.git').exists():
        ignored=subprocess.run(['git','check-ignore','-q','writings/.preview/index.html'],cwd=ROOT).returncode==0
        tracked=subprocess.check_output(['git','ls-files','--','writings/'],cwd=ROOT,text=True).strip()
        if not ignored or tracked: raise RuntimeError('writings/ must be ignored and untracked before creating previews or publications.')
    with tempfile.TemporaryDirectory(prefix='.build-',dir=WRITINGS) as tmp:
        work=Path(tmp); stage=work/'site'; stage.mkdir()
        for name in ('content','public'): shutil.copytree(ROOT/name,stage/name)
        (stage/'scripts').mkdir(); shutil.copy2(ROOT/'scripts/build.py',stage/'scripts/build.py')
        articles=stage/'writings/articles'; articles.mkdir(parents=True)
        for folder in sorted(ARTICLES.iterdir()):
            if not (folder/'article.json').is_file(): continue
            meta=load(folder/'article.json')
            if folder.name!=slug and (folder.name==DEMO or not meta.get('publish',False)): continue
            if folder.name!=slug and not all((folder/'generated'/f).is_file() for f in NEEDED): raise RuntimeError(f'Published article {folder.name} lacks cached output. Restore its generated folder or publish it first.')
            shutil.copytree(folder,articles/folder.name,ignore=shutil.ignore_patterns('generated') if folder.name==slug else None)
        staged=articles/slug; meta=load(staged/'article.json'); meta['publish']=True; save(staged/'article.json',meta)
        print('Compiling selected LaTeX article in isolated staging folder...',flush=True)
        subprocess.run([sys.executable,'-c','import build,sys; p=build.ROOT/"writings/articles"/sys.argv[1]; build.compile_article(p,build.load(p/"article.json"),True)',slug],cwd=stage/'scripts',check=True)
        subprocess.run([sys.executable,str(stage/'scripts/build.py')],cwd=stage,check=True)
        output = stage / 'dist'
        collection = meta.get('collection', 'expository-notes')
        article = output / 'research' / collection / slug
        if not all((article/f).is_file() for f in ('index.html','article.pdf')): raise RuntimeError('Build did not produce both formats.')
        if not publish:
            swap(output,PREVIEW,work/'previous-preview')
            print('Private preview generated. Public dist/ and article metadata unchanged.')
            print('Serve: python3 -m http.server 8001 --bind 127.0.0.1 --directory writings/.preview')
            print(f'Open: http://localhost:8001/research/{collection}/{slug}/')
            return
        if (output/'research/expository-notes'/DEMO).exists(): raise RuntimeError('Refusing to publish the demonstration.')
        original=(selected/'article.json').read_bytes(); old_cache=work/'previous-cache'; had_cache=(selected/'generated').exists()
        swap(staged/'generated',selected/'generated',old_cache)
        try:
            save(selected/'article.json',meta); swap(output,ROOT/'dist',work/'previous-dist')
        except BaseException:
            (selected/'article.json').write_bytes(original); shutil.rmtree(selected/'generated')
            if had_cache: old_cache.rename(selected/'generated')
            raise
        print('Public dist/ updated. Nothing committed or pushed.')
        print(f'Review: dist/research/{collection}/{slug}/')
        print('Review git status and all public output before committing and pushing.')
def main():
    parser=argparse.ArgumentParser(description=__doc__); subs=parser.add_subparsers(dest='action',required=True)
    subs.add_parser('check'); p=subs.add_parser('new'); p.add_argument('slug'); p.add_argument('--title',required=True); p.add_argument('--subject',action='append',default=[]); p.add_argument('--project',action='append',default=[]); p.add_argument('--gre-section')
    for action in ('preview','publish'): subs.add_parser(action).add_argument('slug')
    args=parser.parse_args()
    try:
        check_layout()
        if args.action=='check': check_tools()
        elif args.action=='new': new(args)
        else: build(args.slug,args.action=='publish')
    except (OSError,RuntimeError,subprocess.CalledProcessError,ValueError) as e:
        print(f'Error: {e}',file=sys.stderr); return 1
    return 0
if __name__=='__main__': sys.exit(main())
