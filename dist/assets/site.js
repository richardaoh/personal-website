const $=(s,r=document)=>r.querySelector(s), $$=(s,r=document)=>[...r.querySelectorAll(s)];
const nav=$('.nav-menu'), mobile=$('.mobile-menu');mobile?.addEventListener('click',()=>{const open=nav.classList.toggle('open');mobile.setAttribute('aria-expanded',String(open))});
$$('.nav-menu details').forEach(d=>d.addEventListener('toggle',()=>{if(d.open)$$('.nav-menu details').filter(x=>x!==d).forEach(x=>x.open=false)}));document.addEventListener('click',e=>{if(!e.target.closest('.nav-menu'))$$('.nav-menu details').forEach(x=>x.open=false)});document.addEventListener('keydown',e=>{if(e.key==='Escape')$$('.nav-menu details').forEach(x=>x.open=false)});
const dialog=$('#search-dialog'), field=$('#search-input'), results=$('#search-results');let index;const base=document.documentElement.dataset.base||'./';async function search(){const q=field.value.toLowerCase().trim();results.replaceChildren();if(!q){results.textContent='Search pages, articles, mathematical statements and resources.';return}try{index??=await fetch(base+'search-index.json').then(r=>{if(!r.ok)throw Error();return r.json()});const matches=index.filter(x=>q.split(/\s+/).every(t=>(x.title+' '+x.text).toLowerCase().includes(t))).slice(0,35);if(!matches.length)results.textContent='No matching results.';for(const m of matches){const a=document.createElement('a');a.className='search-result';a.href=base+m.url;const title=document.createElement('strong');title.textContent=m.title;const desc=document.createElement('span');desc.textContent=m.text.slice(0,180);a.append(title,desc);results.append(a)}}catch{results.textContent='Search is unavailable. Open the website through its local HTTP server.'}}$('#search-open')?.addEventListener('click',()=>{dialog.showModal();field.focus();search()});$('#search-close')?.addEventListener('click',()=>dialog.close());field?.addEventListener('input',search);document.addEventListener('keydown',e=>{if((e.ctrlKey||e.metaKey)&&e.key.toLowerCase()==='k'){e.preventDefault();dialog.showModal();field.focus()}});
const slides=$$('.slides img');if(slides.length){let n=0;const show=i=>{n=(i+slides.length)%slides.length;slides.forEach((s,j)=>s.hidden=j!==n);$('.slide-count').textContent=`${n+1} / ${slides.length}`};$('.photo-prev').addEventListener('click',()=>show(n-1));$('.photo-next').addEventListener('click',()=>show(n+1));$('.slideshow').addEventListener('keydown',e=>{if(e.key==='ArrowLeft')show(n-1);if(e.key==='ArrowRight')show(n+1)});show(0)}
const filter=()=>{const s=$('#subject-filter')?.value||'',p=$('#project-filter')?.value||'';$$('[data-note]').forEach(el=>el.hidden=!!((s&&!JSON.parse(el.dataset.subjects).includes(s))||(p&&!JSON.parse(el.dataset.projects).includes(p))))};$$('.filters select').forEach(x=>x.addEventListener('change',filter));
$('#expand-all')?.addEventListener('click',()=>$$('.math-body details').forEach(x=>x.open=true));$('#collapse-all')?.addEventListener('click',()=>$$('.math-body details').forEach(x=>x.open=false));function reveal(){if(!location.hash)return;let id;try{id=decodeURIComponent(location.hash.slice(1))}catch{return}const target=document.getElementById(id);if(target){let el=target;while(el){if(el.tagName==='DETAILS')el.open=true;el=el.parentElement}target.scrollIntoView({block:'start'})}}window.addEventListener('hashchange',reveal);window.addEventListener('load',reveal);
const tip=$('#ref-preview');if(tip){let serial=0;function hide(){serial++;tip.hidden=true;tip.replaceChildren()}async function preview(a){const id=a.hash.slice(1);if(!id)return;const token=++serial;let target,doc=document;try{if(a.pathname!==location.pathname){const response=await fetch(a.href.split('#')[0]);if(!response.ok)return;doc=new DOMParser().parseFromString(await response.text(),'text/html')}target=doc.getElementById(decodeURIComponent(id))}catch{return}if(token!==serial||!target)return;const block=target.closest('.newtheorem,.thebibliography dd,.mathjax-env')||target.closest('p');if(!block)return;const copy=block.cloneNode(true);copy.querySelectorAll('[id]').forEach(x=>x.removeAttribute('id'));copy.removeAttribute('id');copy.querySelectorAll('script').forEach(x=>x.remove());tip.replaceChildren(copy);tip.hidden=false;const r=a.getBoundingClientRect(),w=tip.offsetWidth,h=tip.offsetHeight;tip.style.left=Math.max(12,Math.min(r.left,innerWidth-w-12))+'px';tip.style.top=(r.bottom+h+12>innerHeight?Math.max(12,r.top-h-9):r.bottom+9)+'px';if(window.MathJax?.typesetPromise&&!copy.querySelector('mjx-container'))window.MathJax.typesetPromise([tip]).catch(()=>{})}$$('.math-body a[href*="#"]').filter(a=>a.hash&&a.origin===location.origin).forEach(a=>{a.addEventListener('mouseenter',()=>preview(a));a.addEventListener('mouseleave',hide);a.addEventListener('focus',()=>preview(a));a.addEventListener('blur',hide);a.addEventListener('click',hide)});window.addEventListener('scroll',hide,{passive:true});}
    /* Mathematical article sidenotes */

    (() => {

        const article = document.querySelector('.math-body');
        const page = article?.closest('.article-page');
        const footer = article?.querySelector('.footnotes');

        if (!page || !footer) return;

        const pairs = [];
        const used = new Set();

        for (const ref of article.querySelectorAll(
            '.footnote-mark a[href^="#"]'
        )) {

            if (footer.contains(ref)) continue;

            let id;

            try {
                id = decodeURIComponent(ref.hash.slice(1));
            }
            catch {
                continue;
            }

            const target = document.getElementById(id);

            if (!target || !footer.contains(target)) continue;

            let block = target;

            while (block.parentElement !== footer) {
                block = block.parentElement;
            }

            // Preserve unfamiliar or shared footnote markup.

            if (used.has(block)) return;

            used.add(block);
            pairs.push({ ref, block });
        }

        if (!pairs.length) return;

        const backlinks = footer.querySelectorAll(
            '.footnote-mark a[id]'
        );

        if (backlinks.length !== pairs.length) return;


        // Group paragraphs belonging to each footnote.

        const starts = new Map(
            pairs.map(pair => [pair.block, pair])
        );

        let current = null;

        for (const node of [...footer.childNodes]) {

            const pair = starts.get(node);

            if (pair) {

                current = document.createElement('div');
                current.className = 'article-sidenote';

                footer.insertBefore(current, node);

                pair.note = current;
            }

            if (current) {
                current.appendChild(node);
            }
        }


        // Configure the right-margin layout.

        page.classList.add('has-sidenotes');

        const wide = window.matchMedia('(min-width: 921px)');

        let frame = 0;


        // Position footnotes and prevent overlapping.

        function layout() {

            frame = 0;

            if (!wide.matches) {

                for (const { note } of pairs) {

                    note.hidden = false;
                    note.style.removeProperty('top');
                }

                article.style.removeProperty(
                    '--sidenotes-height'
                );

                return;
            }

            const origin =
                article.getBoundingClientRect().top;

            const visible = [];

            for (const { ref, note } of pairs) {

                note.hidden =
                    !!ref.closest('details:not([open])') ||
                    ref.getClientRects().length === 0;

                if (!note.hidden) {

                    visible.push({
                        note,
                        top: ref.getBoundingClientRect().top - origin
                    });
                }
            }

            visible.sort((a, b) => a.top - b.top);

            let bottom = 0;

            for (const { note, top } of visible) {

                const y = Math.max(0, top, bottom);

                note.style.top = `${y}px`;

                bottom =
                    y + note.getBoundingClientRect().height + 16;
            }

            const height = `${Math.ceil(bottom)}px`;

            if (
                article.style.getPropertyValue(
                    '--sidenotes-height'
                ) !== height
            ) {

                article.style.setProperty(
                    '--sidenotes-height',
                    height
                );
            }
        }


        // Update footnote positions when the layout changes.

        function schedule() {

            if (!frame) {
                frame = requestAnimationFrame(layout);
            }
        }

        wide.addEventListener('change', schedule);

        window.addEventListener('resize', schedule);

        window.addEventListener('load', () => {

            schedule();

            window.MathJax?.startup?.promise?.then(
                schedule,
                schedule
            );
        });

        article.addEventListener('toggle', schedule, true);

        document.fonts?.ready.then(schedule);

        if ('ResizeObserver' in window) {

            const observer = new ResizeObserver(schedule);

            observer.observe(article);

            for (const { note } of pairs) {
                observer.observe(note);
            }
        }

        layout();

    })();
