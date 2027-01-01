#!/usr/bin/env python3

"""Build portable static site, compiling each article once from its TeX source."""

import json, shutil, subprocess, tempfile, re, argparse, html

from pathlib import Path

from collections import defaultdict

from datetime import date

from bs4 import BeautifulSoup, Comment

ROOT=Path(__file__).resolve().parents[1]; DIST=ROOT/'dist'; C=ROOT/'content'

E=lambda s:html.escape(str(s),quote=True)

PLACEHOLDER = '<p class="placeholder">To be written!</p>'

def load(p):return json.loads(p.read_text())

profile=load(C/'profile.json'); name=profile['name']; index=[]

SITE="https://richardaoh.com/"; page_urls=[]

navgroups = {

    'Research': [

        ('Current Studies', 'research/current-studies/'),

        ('Projects & Personal Investigations', 'research/projects/'),

        ('Expository Notes', 'research/expository-notes/')

    ],

    'Personal Interests': [

        ('Personal Interests', 'personal-interests/')

    ],

    'Resources': [

        ('Probabilistic Topology', 'resources/probabilistic-topology/'),

        ('LE∀N', 'resources/lean/')

    ]

}

def page(path,title,body,article=False,head='',search=True):

    depth=len(Path(path).parts); base='../'*depth or './'; current=lambda url:' aria-current="page"' if path==url else ''

    nav=f'<a href="{base}"{current("")}>About</a>'

    for group,items in navgroups.items():

        if group == 'Personal Interests':

            label, url = items[0]

            nav += f'<a href="{base}{url}"{current(url)}>{E(label)}</a>'

            continue

        nav += f'<details><summary>{E(group)}</summary><div class="dropdown">'

        for label, url in items:

            if url == 'resources/lean/':

                label_html = (

                    '<code class="lean-nav-label">'

                    '<span class="lean-l">L</span>'

                    '<span class="lean-e">E</span>'

                    '<span class="lean-forall"><span class="lean-forall-glyph">∀</span></span>'

                    '<span class="lean-n">N</span>'

                    '</code>'

                )

            else:

                label_html = E(label)

            nav += f'<a href="{base}{url}"{current(url)}>{label_html}</a>'

        nav += '</div></details>'

    nav+='<button class="icon" id="search-open" type="button" aria-label="Search website"><svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.7"><circle cx="10.5" cy="10.5" r="6.5"/><path d="m16 16 5 5"/></svg></button>'

    # Article HTML is compiled from trusted local LaTeX; do not use untrusted input.

    out=f'''<!doctype html><html lang="en" data-base="{base}"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1"><title>{E(title)} | {E(name)}</title><link rel="stylesheet" href="{base}assets/site.css"><link rel="canonical" href="{E(SITE+path)}">{head}</head><body><header class="site-header"><div class="nav-inner"><a class="brand" href="{base}">{E(name)}</a><button class="mobile-menu" aria-expanded="false" aria-controls="navigation">Menu</button><nav id="navigation" class="nav-menu" aria-label="Main navigation">{nav}</nav></div></header><main class="page{' article-page' if article else ''}">{body}</main><footer class="site-footer"><span>© {date.today().year} {E(name)}</span><span>Site updated {date.today().strftime('%B %Y')}</span></footer><dialog id="search-dialog"><div class="search-head"><h2>Search</h2><button id="search-close" aria-label="Close search">×</button></div><input id="search-input" class="search-input" type="search" placeholder="Search the website…" aria-label="Search query"><div id="search-results" aria-live="polite"></div></dialog><div id="ref-preview" class="ref-preview" role="tooltip" hidden></div><script src="{base}assets/site.js" defer></script></body></html>'''

    dest=DIST/path; dest.mkdir(parents=True,exist_ok=True); (dest/'index.html').write_text(out,encoding='utf-8')

    page_urls.append(SITE+path)

    if search:index.append({'url':path,'title':title,'text':' '.join(BeautifulSoup(body,'html.parser').stripped_strings)})

def compile_article(
    folder, meta, recompile, cache_dir=None,
    *,
    output_prefix=None,
    heading=None
):
    slug = folder.name
    collection = meta.get('collection', 'expository-notes')

    if collection not in {'expository-notes', 'projects'}:
        raise ValueError(f'Unknown article collection: {collection}')

    if output_prefix is None:
        output_prefix = f'research/{collection}/'

    path = output_prefix + slug + '/'
    dest = DIST / path
    dest.mkdir(parents=True, exist_ok=True)

    collection_title = heading if heading is not None else (
        'Projects & Personal Investigations'
        if collection == 'projects'
        else 'Expository Notes'
    )

    cache = Path(cache_dir) if cache_dir is not None else folder / 'generated'

    cache.mkdir(parents=True, exist_ok=True)

    if recompile or not all((cache/f).exists() for f in ['main.html','main.css','main.pdf','main.aux']):

        with tempfile.TemporaryDirectory() as t:

            w=Path(t)/'article'; shutil.copytree(folder,w,ignore=shutil.ignore_patterns('generated'))

            subprocess.run(['latexmk','-pdf','-interaction=nonstopmode','-halt-on-error','main.tex'],cwd=w,check=True)

            subprocess.run(['make4ht','-u','-f','html5','main.tex','mathjax,fn-in'],cwd=w,check=True)

            files = ['main.html', 'main.css', 'main.aux', 'main.pdf']

            for f in files:

                if not (w / f).is_file():

                    raise RuntimeError(f'Compilation did not produce {f} for {slug}')

            for f in files:

                shutil.copy2(w / f, cache / f)

            # Generated images, diagrams and other converter assets, if present.

            for f in w.rglob('*'):

                if f.is_file() and f.suffix.lower() in {'.svg','.png','.jpg','.jpeg','.gif','.webp'}:

                    rel=f.relative_to(w); (cache/rel).parent.mkdir(parents=True,exist_ok=True); shutil.copy2(f,cache/rel)

    shutil.copy2(cache/'main.pdf',dest/'article.pdf')

    for f in cache.rglob('*'):

        if f.is_file() and f.suffix.lower() in {'.svg','.png','.jpg','.jpeg','.gif','.webp'}:

            rel=f.relative_to(cache); (dest/rel).parent.mkdir(parents=True,exist_ok=True); shutil.copy2(f,dest/rel)

    soup=BeautifulSoup((cache/'main.html').read_text(),'html.parser'); body=soup.body

    toc=body.select_one('.tableofcontents'); toc_html=''

    if toc:

        for row in toc.select('span.sectionToc,span.subsectionToc,span.subsubsectionToc'):

            a=row.find('a',href=True)

            if a:toc_html+=f'<a class="{E(row.get("class",[""])[0])}" href="{E(a["href"])}">{E(row.get_text(" ",strip=True))}</a>'

        toc.decompose()

    for x in body.select('.maketitle,#contents,script'):x.decompose()

# Identify section-level references.

    reference_prefixes = (

        'Primary reference:',

        'Supplementary references:',

        'Further reading:'

    )

    for p in body.select('p'):

        if p.get_text(' ', strip=True).startswith(reference_prefixes):

            p['class'] = [

                *p.get('class', []),

                'section-reference'

            ]

    # Keep TeX4ht anchor IDs but also attach author-facing stable label IDs from reference comments.

    aliases={}

    if (cache/'main.aux').exists():

        for label,anchor in re.findall(r"\\newlabel\{([^}]+)\}\{\{\\rEfLiNK\{([^}]+)\}", (cache/'main.aux').read_text()):

            aliases[anchor]=label

    for a in body.select('a[href^="#"]'):

        for c in a.find_all(string=lambda x:isinstance(x,Comment)):

            m=re.search(r'tex4ht:ref:\s*(\S+)',str(c))

            if m:aliases[a['href'][1:]]=m.group(1)

    for old,label in aliases.items():

        target=body.find(id=old)

        if target and not body.find(id=label):

            alias=soup.new_tag('span',id=label);target.insert_after(alias)

            for a in body.select('a[href]'):

                if a['href']=='#'+old:a['href']='#'+label

    # Move blank title bars out of display; preserve TeX-generated box colors.

    for x in body.select('.tcolorbox-title'):

        if not x.get_text(strip=True) and not x.find(['img','svg']):x.decompose()

    defaults=meta.get('collapse',{}); per=meta.get('collapse_overrides',{})

    proof_number=0

    for block in list(body.select('.proof,.tcolorbox')):

        h=block.select_one('.newtheorem .head')

        kind='proof' if 'proof' in block.get('class',[]) else next((k for k in ['Example','Black Box'] if h and h.get_text(strip=True).startswith(k+' ')),None)

        if not kind:continue

        if kind=='proof':

            proof_number+=1

            block['id']=f'proof-{proof_number}'

        heading = 'Proof' if kind == 'proof' else h.get_text(' ', strip=True)

        if kind == 'Example':
            match = re.match(r'^Example\s+[\w.]+', heading)
            if match:
                heading = match.group(0).rstrip('.')

        labels=[s['id'] for s in [block,*block.select('[id]')] if s.has_attr('id') and s['id'] in per]; is_open=per.get(labels[0],defaults.get(kind,False)) if labels else defaults.get(kind,False)

        detail=soup.new_tag('details');detail['class']=['collapse-proof' if kind=='proof' else 'collapse-box']

        if is_open:detail['open']=''

        summary=soup.new_tag('summary');summary.string=heading;detail.append(summary);block.wrap(detail)

    # Use the actual TeX4ht color declarations, not hand-translated colors. Scope all rules to the article.

    css=(cache/'main.css').read_text(); rules=re.findall(r'([^{}]+)\{([^{}]+)\}',css)

    scoped=[]

    for sel,style in rules:
        
        if re.search(r'\b(?:tabular|hline|cline|td[01]{2})\b', sel):
            scoped.append(
                '.math-body :is(' + sel.strip() + '){' + style + '}'
            )
            continue

        if ('tcolobox-' in sel and (' .tcolorbox-content' in sel or ' .tcolorbox-title' in sel)) or 'span#textcolor' in sel:

            if ' .tcolorbox-content' in sel:

                style=re.sub(r'(border:\s*)1px\b',r'\g<1>2px',style)

            scoped.append('.math-body '+sel.strip()+'{'+style+'}')

    (dest/'article.css').write_text('\n'.join(scoped))

    raw = body.decode_contents()

    title = meta['title']

    status = meta.get('status', '')

    subjects = meta.get('subjects', [])

    subjects_html = ''

    if subjects:

        subjects_html = (

            '<div class="article-subjects">'

            + ''.join(

                f'<span class="tag">{E(subject)}</span>'

                for subject in subjects

            )

            + '</div>'

        )

    # Personal preface

    preface = meta.get('preface', '').strip()

    preface_html = ''

    if preface:

        preface_html = (

            '<section class="article-preface">'

            '<h2>Personal Preface</h2>'

            + ''.join(

                f'<p>{E(paragraph.strip())}</p>'

                for paragraph in preface.split('\n\n')

                if paragraph.strip()

            )

            + '</section>'

        )

    main = (

        '<aside class="toc" aria-label="Table of contents">'

        '<h2>Contents</h2>'

        f'{toc_html}'

        '</aside>'

        '<div>'

        '<div class="article-head">'

        f'<div class="eyebrow">{E(collection_title)}</div>'

        f'<h1>{E(title)}</h1>'

        f'{subjects_html}'

        f'<p class="article-meta">{E(name)} · {E(status)}</p>'

        '<div class="article-tools">'

        '<button id="expand-all">Expand all</button>'

        '<button id="collapse-all">Collapse all</button>'

        '</div>'

        '</div>'

        f'{preface_html}'

        f'<article class="math-body">{raw}</article>'

        '</div>'

    )

    head = '''<link rel="stylesheet" href="article.css"><script>window.MathJax={tex:{tags:'ams'},options:{skipHtmlTags:['script','noscript','style','textarea','pre','code']}};</script><script defer src="https://cdn.jsdelivr.net/npm/mathjax@4/tex-chtml.js"></script>'''

    page(path, title, main, True, head)

    for b in body.select('.newtheorem'):

        h = b.select_one('.head')

        a = b.select_one('[id]')

        if h and a:

            index.append({

                'url': path + '#' + a['id'],

                'title': h.get_text(' ', strip=True) + ' — ' + title,

                'text': b.get_text(' ', strip=True)

            })

    return path

def build_math_gre(args, source):

    root = ROOT / 'writings' / 'resources' / 'math-gre'

    sections = load(root / 'sections.json')

    content = '<h1>Math GRE</h1>'

    content += source.read_text(encoding='utf-8')

    content += '<ul class="reading-list">'

    for section_slug, section_title in sections.items():

        if not re.fullmatch(r'[a-z0-9]+(?:-[a-z0-9]+)*', section_slug):

            raise ValueError(f'Invalid Math GRE section: {section_slug}')

        content += (

            f'<li><a href="{E(section_slug)}/">'

            f'{E(section_title)}</a></li>'

        )

        prefix = f'resources/math-gre/{section_slug}/'

        section_content = (

            '<p><a href="../">Math GRE</a></p>'

            f'<h1>{E(section_title)}</h1>'

        )

        count = 0

        for folder in sorted((root / section_slug).glob('*')):

            if not all(

                (folder / filename).is_file()

                for filename in ('article.json', 'main.tex')

            ):

                continue

            meta = load(folder / 'article.json')

            cache_dir = (

                ROOT / 'writings' / '.preview-cache'

                / 'math-gre' / section_slug / folder.name

            )

            compile_key = (

                f'math-gre/{section_slug}/{folder.name}'

            )

            recompile = (

                args.compile

                or compile_key in args.compile_article

            )

            compile_article(

                folder,

                meta,

                recompile,

                cache_dir=cache_dir,

                output_prefix=prefix,

                heading=f'Math GRE · {section_title}'

            )

            relative = folder.name + '/'

            section_content += (

                '<div class="index-item">'

                f'<h3>{E(meta["title"])}</h3>'

                f'<p class="muted">{E(meta.get("status", ""))}</p>'

                f'<p>{E(meta.get("description", ""))}</p>'

                f'<p><a class="read-online" href="{E(relative)}">'

                'Read Online</a> &nbsp; '

                f'<a class="read-online" href="{E(relative)}article.pdf">'

                'PDF</a></p></div>'

            )

            count += 1

        if count == 0:

            section_content += PLACEHOLDER

        page(

            prefix,

            f'Math GRE — {section_title}',

            section_content

        )

    content += '</ul>'

    page('resources/math-gre/', 'Math GRE', content)

def main():

    global DIST

    ap = argparse.ArgumentParser()

    ap.add_argument('--compile', action='store_true')

    ap.add_argument('--include-demo', action='store_true')

    ap.add_argument('--private-preview', action='store_true')

    ap.add_argument('--compile-article', action='append', default=[])

    args = ap.parse_args()

    if not args.private_preview:

        build_site(args)

        return

    # Build privately in a staging directory. Keep the previous preview

    # available if any article fails to compile.

    preview = ROOT / 'writings' / '.preview'

    with tempfile.TemporaryDirectory(prefix='.preview-build-', dir=preview.parent) as temp:

        staging = Path(temp)

        DIST = staging / 'site'

        backup = staging / 'previous-preview'

        try:

            build_site(args)

            if preview.exists():

                preview.rename(backup)

            try:

                DIST.rename(preview)

            except BaseException:

                if backup.exists():

                    backup.rename(preview)

                raise

        finally:

            DIST = ROOT / 'dist'

    print('Private preview ready:', preview)

def build_site(args):

    math_gre_source = ROOT / 'writings' / 'resources' / 'math-gre.html'

    include_math_gre = args.private_preview and math_gre_source.is_file()

    navgroups['Resources'] = [

        item for item in navgroups['Resources']

        if item[1] != 'resources/math-gre/'

    ]

    if include_math_gre:

        navgroups['Resources'].append(

            ('Math GRE', 'resources/math-gre/')

        )

    if DIST.exists():shutil.rmtree(DIST)

    shutil.copytree(ROOT/'public',DIST); (DIST/'.nojekyll').touch()

    intro = E(profile.get('introduction', ''))

    email = profile.get('email', '')

    emailhtml = f'<p class="email"><a href="mailto:{E(email)}">{E(email)}</a></p>' if email else ''

    footnotes = profile.get('footnotes', {})

    used_footnotes = []

    def footnote_reference(match):

        key = match.group(1)

        if key not in footnotes:

            return match.group(0)

        if key not in used_footnotes:

            used_footnotes.append(key)

        number = used_footnotes.index(key) + 1

        return (

            f'<sup class="footnote-ref">'

            f'<a href="#footnote-{number}">{number}</a>'

            f'</sup>'

        )

    intro = re.sub(r'\[\^([A-Za-z0-9_-]+)\]', footnote_reference, intro)

    introhtml = ''.join(

        f'<p>{paragraph}</p>'

        for paragraph in intro.split('\n\n')

        if paragraph.strip()

    )

    introhtml = (

        f'<div class="profile-main">'

        f'<h1>{E(name)}</h1>'

        f'{emailhtml}'

        f'{introhtml}'

        f'</div>'

    )

    if used_footnotes:

        introhtml += '<div class="profile-footnotes"><ol>'

        for number, key in enumerate(used_footnotes, 1):

            introhtml += (

                f'<li id="footnote-{number}">'

                f'{E(footnotes[key])}</li>'

            )

        introhtml += '</ol></div>'

    page(

        '',

        'About',

        f'<section class="profile">'

        f'<img src="images/Front_Profile.jpeg" alt="Portrait of {E(name)}">'

        f'<div class="profile-copy">'

        f'{introhtml}'

        f'</div>'

        f'</section>'

    )

    studies = load(C/'current-studies.json')

    state = ' is-muted' if studies.get('muted', True) else ''

    content = f'<section class="current-studies{state}">'

    content += '<h1>Current Studies</h1>'

    introduction = studies.get('introduction', '').strip()

    for paragraph in introduction.split('\n\n'):

        if paragraph.strip():

            content += f'<p class="lead">{E(paragraph)}</p>'

    study_groups = [

        ('Current Courses', 'courses', 'Course')

    ]

    for section_title, key, default_title in study_groups:

        content += '<section class="study-group">'

        content += f'<h2 class="study-heading">{E(section_title)}</h2>'

        content += '<div class="course-list">'

        for number, study in enumerate(studies.get(key, []), 1):

            code = study.get('code', '').strip()

            title = study.get('title', '').strip()

            description = study.get('description', '').strip()

            heading = ': '.join(

                part for part in (code, title) if part

            ) or f'{default_title} {number}'

            content += '<section class="course-box">'

            content += f'<h3>{E(heading)}</h3>'

            if description:

                content += f'<p>{E(description)}</p>'

            content += '</section>'

        content += '</div></section>'

    # Current Readings

    content += '<section class="study-group current-readings">'

    content += '<h2 class="study-heading">Current Readings</h2>'

    content += '<ul class="reading-list">'

    footnotes = []

    for reading in studies.get('current_readings', []):

        citation = E(reading.get('citation', ''))

        url = reading.get('url', '').strip()

        footnote = reading.get('footnote', '').strip()

        if url:

            citation_html = (

                f'<a href="{E(url)}" '

                f'target="_blank" rel="noopener noreferrer">'

                f'{citation}</a>'

            )

        else:

            citation_html = citation

        if footnote:

            fn_number = len(footnotes) + 1

            citation_html += (

                f'<sup class="footnote-ref">'

                f'<a href="#footnote-{fn_number}">'

                f'{fn_number}</a></sup>'

            )

            footnotes.append((fn_number, footnote))

        content += f'<li>{citation_html}</li>'

    content += '</ul>'

    if footnotes:

        content += '<div class="profile-footnotes"><ol>'

        for fn_number, footnote in footnotes:

            content += (

                f'<li id="footnote-{fn_number}">'

                f'{E(footnote)}</li>'

            )

        content += '</ol></div>'

    content += '</section>'

    page('research/current-studies/', 'Current Studies', content)

    # Collect mathematical writings

    notes = []

    project_articles = []

    for folder in sorted((ROOT / 'writings/articles').glob('*')):

        if not (folder / 'article.json').is_file() or not (folder / 'main.tex').is_file():

            continue

        meta = load(folder / 'article.json')

        if args.private_preview:

            if folder.name == 'template-demo':

                continue

        elif not meta.get('publish', False):

            if not (args.include_demo and folder.name == 'template-demo'):

                continue

        recompile = (

            args.compile

            or folder.name in args.compile_article

        )

        cache_dir = (

            ROOT / 'writings' / '.preview-cache' / folder.name

            if args.private_preview else None

        )

        path = compile_article(

            folder,

            meta,

            recompile,

            cache_dir=cache_dir

        )

        if meta.get('collection', 'expository-notes') == 'projects':

            project_articles.append((meta, path))

        else:

            notes.append((meta, path))

    # Projects & Personal Investigations

    projects = load(C / 'projects.json')

    groups = defaultdict(list)

    for project in projects:

        groups[project.get('subject', 'Other')].append(project)

    content = '<h1>Projects &amp; Personal Investigations</h1>'

    # Keep project cards visible while their articles are private.
    card_file = C / 'project-cards.json'
    cards = load(card_file) if card_file.is_file() else {}
    for _, article_path in project_articles:
        cards.pop(article_path.rstrip('/').split('/')[-1], None)
    if not projects and not project_articles and not cards:

        content += PLACEHOLDER

    for subject, items in groups.items():

        content += f'<h2>{E(subject)}</h2>'

        for item in sorted(

            items,

            key=lambda x: x.get('date', ''),

            reverse=True

        ):

            content += (

                '<div class="index-item">'

                f'<h3>{E(item["title"])}</h3>'

                f'<p class="muted">{E(item.get("date", ""))} · '

                f'{E(item.get("status", ""))}</p>'

                f'<p>{E(item.get("description", ""))}</p>'

                + ''.join(

                    f'<a href="{E(link["url"])}">{E(link["label"])}</a> '

                    for link in item.get('links', [])

                )

                + '</div>'

            )

    listings = {path.rstrip('/').split('/')[-1]: (meta, path)
                for meta, path in project_articles}
    listings.update({slug: (card, None) for slug, card in cards.items()})
    for slug in sorted(listings):
        meta, path = listings[slug]
        if path is None:
            content += (
                '<div class="index-item">'
                f'<h3>{E(meta["title"])}</h3>'
                f'<p class="muted">{E(meta.get("status", ""))}</p>'
                f'<p>{E(meta.get("description", ""))}</p>'
                + ''.join(f'<span class="tag">{E(tag)}</span>' for tag in meta.get('subjects', []))
                + '</div>'
            )
            continue

        relative = path.removeprefix('research/projects/')

        content += (

            '<div class="index-item">'

            f'<h3>{E(meta["title"])}</h3>'

            f'<p class="muted">{E(meta.get("status", ""))}</p>'

            f'<p>{E(meta.get("description", ""))}</p>'

            f'<p><a class="read-online" href="{E(relative)}">'

            'Read Online</a></p>'

            + ''.join(

                f'<span class="tag">{E(subject)}</span>'

                for subject in meta.get('subjects', [])

            )

            + '</div>'

        )

    page(

        'research/projects/',

        'Projects & Personal Investigations',

        content

    )

    subjects=sorted({x for m,_ in notes for x in m.get('subjects',[])}); projects=sorted({x for m,_ in notes for x in m.get('projects',[])})

    content = '<h1>Expository Notes</h1>' + PLACEHOLDER

    if notes:

        content += '<div class="filters">'

        for label, key, values in [

            ('Subject', 'subject', subjects)

        ]:

            content += (

                f'<label>{label}'

                f'<select id="{key}-filter">'

                '<option value="">All</option>'

                + ''.join(

                    f'<option>{E(x)}</option>'

                    for x in values

                )

                + '</select></label>'

            )

        content += '</div>'

    for meta, path in notes:

        relative = path.removeprefix('research/expository-notes/')

        content += (

            f'<div class="index-item" data-note '

            f'data-subjects="{E(json.dumps(meta.get("subjects", [])))}" '

            f'data-projects="{E(json.dumps(meta.get("projects", [])))}">'

            f'<h3>{E(meta["title"])}</h3>'

            f'<p class="muted">{E(meta.get("status", ""))}</p>'

            f'<p>{E(meta.get("description", ""))}</p>'

            f'<p><a class="read-online" href="{E(relative)}">Read Online</a></p>'

            + ''.join(

                f'<span class="tag">{E(x)}</span>'

                for x in meta.get('subjects', []) + meta.get('projects', [])

            )

            + '</div>'

        )

    page('research/expository-notes/', 'Expository Notes', content)

    # Personal Interests

    interests = profile.get('personal_interests', '').strip()

    content = (

        f'<p class="lead">{E(interests)}</p>'

        if interests else ''

    )

    photos = [

        'Personal_Interests_Photo_1.png',

        'Personal_Interests_Photo_2.png',

        'Personal_Interests_Photo_3.jpeg',

        'Personal_Interests_Photo_4.jpeg',

        'Personal_Interests_Photo_5.jpeg'

    ]

    content += '<section class="personal-gallery" aria-label="Photo gallery">'

    content += '<div class="personal-photo-window">'

    for number, photo in enumerate(photos, 1):

        hidden = '' if number == 1 else ' hidden'

        content += (

            f'<img class="personal-photo" '

            f'src="../images/{E(photo)}" '

            f'alt="Personal photograph {number}"'

            f'{hidden}>'

        )

    content += '</div>'

    content += '''

        <div class="personal-photo-controls">

            <button type="button"

                    class="personal-photo-button"

                    id="personal-photo-prev"

                    aria-label="Previous photograph">

                ←

            </button>

            <button type="button"

                    class="personal-photo-button"

                    id="personal-photo-next"

                    aria-label="Next photograph">

                →

            </button>

        </div>

    '''

    content += '</section>'

    content += '''

        <script>

            (() => {

                const gallery = document.querySelector(

                    '.personal-gallery'

                );

                const photos = gallery.querySelectorAll(

                    '.personal-photo'

                );

                const prev = gallery.querySelector(

                    '#personal-photo-prev'

                );

                const next = gallery.querySelector(

                    '#personal-photo-next'

                );

                let current = 0;

                function showPhoto(index) {

                    current = (

                        index + photos.length

                    ) % photos.length;

                    photos.forEach((photo, i) => {

                        photo.hidden = (i !== current);

                    });

                }

                prev.addEventListener('click', () => {

                    showPhoto(current - 1);

                });

                next.addEventListener('click', () => {

                    showPhoto(current + 1);

                });

                showPhoto(0);

            })();

        </script>

    '''

    page('personal-interests/', 'Personal Interests', content)

    resources = load(C/'resources.json')

    for slug, title in [

        ('probabilistic-topology', 'Probabilistic Topology'),

        ('lean', 'LE∀N')

    ]:

        if slug == 'lean':

            content = (

                '<h1 class="lean-heading">'

                '<code>'

                '<span class="lean-l">L</span>'

                '<span class="lean-e">E</span>'

                '<span class="lean-forall"><span class="lean-forall-glyph">∀</span></span>'

                '<span class="lean-n">N</span>'

                '</code>'

                '</h1>'

            )

            content += PLACEHOLDER

            page('resources/lean/', 'LE∀N', content)

            continue

        if slug == 'probabilistic-topology':

            content = f'<h1>{E(title)}</h1>'

            content += (

                '<p class="lead">'

                'Below are some current studies that deal with '

                '(potentially adjacent) subjects in the intersection '

                'of topology and probability. The list will be '

                'substantially updated and organized later.'

                '</p>'

            )

            content += '<ul class="bibliography-list">'

            for item in resources[slug]:

                content += (

                    f'<li id="{E(item["key"])}">'

                    f'{item["citation_html"]}'

                )

                if item['key'] == 'evenzohar2017modelsofrandomknots':

                    content += (

                        '<p class="muted">'

                        'This paper was recommended by '

                        '<a href="https://seblackwell.com/">Sarah</a> '

                        'during IAS/PCMI 2026 USS.'

                        '</p>'

                    )

                content += '</li>'

                index.append({

                    'url': 'resources/' + slug + '/#' + item['key'],

                    'title': title,

                    'text': BeautifulSoup(

                        item['citation_html'], 'html.parser'

                    ).get_text(' ', strip=True)

                })

            content += '</ul>'

            page('resources/' + slug + '/', title, content)

            continue

        groups=defaultdict(list)

        for item in resources[slug]:groups[item['subject']].append(item)

        content=f'<h1>{title}</h1>'

        if slug=='probabilistic-topology':content+='<p class="lead">Below are some current studies that deal with (potentially adjacent) subjects in the intersection of topology and probability. The list will be substantially updated and organized later.</p>'

        if not groups:

            content += PLACEHOLDER

        for subject,items in groups.items():

            content+=f'<section class="resource-group"><h2>{E(subject)}</h2>'

            for item in items:

                content+=f'<div id="{E(item["key"])}" class="citation">{item["citation_html"]}'

                if item['key']=='evenzohar2017modelsofrandomknots':content+='<p class="muted">This paper was recommended by <a href="https://seblackwell.com/">Sarah</a> during IAS/PCMI 2026 USS.</p>'

                content+='</div>';index.append({'url':'resources/'+slug+'/#'+item['key'],'title':subject+' — '+title,'text':BeautifulSoup(item['citation_html'],'html.parser').get_text(' ',strip=True)})

            content+='</section>'

        page('resources/'+slug+'/',title,content)

    if include_math_gre:

        build_math_gre(args, math_gre_source)

    (DIST/'robots.txt').write_text('User-agent: *\nAllow: /\nSitemap: '+SITE+'sitemap.xml\n')

    (DIST/'sitemap.xml').write_text('<?xml version="1.0" encoding="UTF-8"?>\n<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">\n'+''.join('<url><loc>'+E(u)+'</loc></url>\n' for u in page_urls)+'</urlset>\n')

    (DIST/'404.html').write_text('<!doctype html><html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1"><meta name="robots" content="noindex"><title>Page not found | Richard A. Oh</title><link rel="stylesheet" href="/assets/site.css"></head><body><main class="page"><h1>Page not found</h1><p>The requested page does not exist.</p><p><a href="/">Return to About</a></p></main></body></html>')

    (DIST/'search-index.json').write_text(json.dumps(index,ensure_ascii=False),encoding='utf-8');print('Built',len(list(DIST.rglob('index.html'))),'pages in',DIST)

if __name__=='__main__':main()
