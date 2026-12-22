#!/usr/bin/env python3
"""Build the Pleroma Archive from the files in texts/.

    pip install -r tools/requirements.txt
    python3 tools/build.py            writes the site to _site/
    python3 tools/build.py --strict   the same, but exits 1 if any text was held back

Every file in texts/sourced/<section>/ or texts/submitted/<section>/ becomes a page.
How to write one: texts/README.md. A text with details missing is held back, never
published half-labelled, and the rest of the site still builds.
"""
import datetime, html, json, os, re, shutil, sys, unicodedata
from pathlib import Path
from string import Template

import mammoth, markdown, nh3

ROOT = Path(__file__).resolve().parent.parent
TEXTS, SITE, OUT = ROOT / 'texts', ROOT / 'site', ROOT / '_site'
URL = 'https://tribbles69.github.io/pleroma-archive/'      # the site's address: change it here when it has its own domain
# where the submission form sends to (tools/submission-form/README.md). Empty: the page offers email only
FORM_URL = ''
KINDS = {'sourced': 'Restored & sourced texts', 'submitted': 'Community submissions'}
TYPES = {'.txt', '.md', '.docx', '.pdf'}
FIELDS = {
    'title': 'title', 'author': 'author', 'by': 'author', 'contributor': 'author', 'attribution': 'author',
    'translator': 'translator', 'translation': 'translator', 'date': 'date', 'original date': 'date',
    'language': 'language', 'original language': 'language', 'source': 'source', 'rights': 'rights', 'licence': 'rights',
    'license': 'rights', 'permission': 'rights', 'about': 'about', 'description': 'about', 'note': 'about',
    'tradition': 'tradition', 'codex': 'codex', 'added': 'added', 'status': 'status', 'order': 'order', 'layout': 'layout',
}
RIGHTS = re.compile(r'^(public domain|cc0|cc[ -]by(-sa)?\b|original\b|by permission|permission)', re.I)
TAGS = {'p', 'br', 'em', 'strong', 'i', 'b', 'h2', 'h3', 'h4', 'h5', 'h6', 'ul', 'ol', 'li', 'blockquote', 'hr', 'sup', 'sub', 'a',
        'table', 'thead', 'tbody', 'tr', 'th', 'td'}
esc = html.escape


class Held(Exception):
    """Something about a text that the curator has to fix before it is published."""


def slugify(s):
    s = unicodedata.normalize('NFKD', s.replace('æ', 'ae').replace('œ', 'oe').replace('Æ', 'Ae').replace('Œ', 'Oe')).encode('ascii', 'ignore').decode().lower()
    return re.sub(r'[^a-z0-9]+', '-', s.replace("'", '')).strip('-')


def pretty(folder):
    small = {'and', 'of', 'the', 'in', 'on', 'to'}
    words = re.split(r'[-_ ]+', folder)
    roman = re.compile(r'x{0,2}(ix|iv|v?i{0,3})')
    return ' '.join(w if i and w in small else w.upper() if w and roman.fullmatch(w) else w[:1].upper() + w[1:] for i, w in enumerate(words))


def decode(raw):
    if raw[:2] in (b'\xff\xfe', b'\xfe\xff'):
        return raw.decode('utf-16')
    for enc in ('utf-8-sig', 'cp1252'):
        try:
            return raw.decode(enc)
        except UnicodeDecodeError:
            pass
    raise Held('its characters could not be read. Save it as UTF-8 text and upload it again')


def split_details(text):
    """The 'Name: value' lines at the top, and the rest. Details end at the first blank line or a line of dashes."""
    lines = text.replace('\r\n', '\n').replace('\r', '\n').lstrip('\n').split('\n')
    if lines and lines[0].strip() == '---':      # a Markdown front-matter fence is fine too
        lines = lines[1:]
    d, i = {}, 0
    for i, line in enumerate(lines + ['']):
        m = re.match(r'\s*([A-Za-z ]{2,20}?)\s*:\s*(.*)$', line)
        key = m and FIELDS.get(m[1].lower())
        if not key:
            break
        d[key] = m[2].strip().strip('"')
    if not d:
        return {}, '\n'.join(lines)
    rest = lines[i:]
    # a mistyped detail must not quietly become the first line of the text
    if rest and rest[0].strip() and not re.fullmatch(r'\s*-{3,}\s*', rest[0]):
        raise Held(f'I didn\'t understand the line "{rest[0].strip()[:60]}" among its details. Leave a blank line after the details')
    if rest and re.fullmatch(r'\s*-{3,}\s*', rest[0]):
        rest = rest[1:]
    while rest and not rest[0].strip():
        rest = rest[1:]
    if rest and d and re.fullmatch(r'\s*-{3,}\s*', rest[0]):
        rest = rest[1:]
    return d, '\n'.join(rest).strip('\n')


def clean(h):
    """Submissions come from strangers: only plain formatting gets through."""
    return nh3.clean(h, tags=TAGS, attributes={'a': {'href'}}, url_schemes={'http', 'https', 'mailto'})


def from_txt(body, layout):
    out = []
    for para in re.split(r'\n\s*\n', body):
        lines = [l.rstrip() for l in para.split('\n') if l.strip()]
        if not lines:
            continue
        # short lines are verse and keep their breaks; long ones are a paragraph wrapped by an editor
        # (all but the last line nearly the same length). "Layout: verse" or "Layout: prose" settles it.
        long = max(map(len, lines))
        wrapped = long > 60 or (long > 40 and len(lines) > 1 and min(map(len, lines[:-1])) > long * .75)
        verse = layout == 'verse' or (layout != 'prose' and len(lines) > 1 and not wrapped)
        out.append('<p>' + ('<br>' if verse else ' ').join(esc(l.strip(), quote=False) for l in lines) + '</p>')
    return '\n'.join(out)


def from_md(body):
    h = markdown.markdown(body, extensions=['tables', 'sane_lists', 'smarty'])
    return re.sub(r'(</?)h1\b', r'\1h2', h)


def from_docx(path):
    with open(path, 'rb') as f:
        h = mammoth.convert_to_html(f, convert_image=mammoth.images.img_element(lambda i: {'src': ''})).value
    return re.sub(r'(</?)h1\b', r'\1h2', h)


def docx_details(h):
    """Details typed as the first lines of a Word document."""
    paras = re.findall(r'<(?:p|h\d)>.*?</(?:p|h\d)>', h, re.S)
    d, used = {}, 0
    for p in paras:
        lines = [html.unescape(re.sub(r'<[^>]+>', '', l)) for l in re.split(r'<br ?/?>', p)]
        got = [re.match(r'\s*([A-Za-z ]{2,20}?)\s*:\s*(.*)$', l) for l in lines]
        if not all(m and m[1].lower() in FIELDS for m in got):
            break
        for m in got:
            d[FIELDS[m[1].lower()]] = m[2].strip()
        used += 1
    for p in paras[:used]:
        h = h.replace(p, '', 1)
    return d, h


def plain(h):
    h = re.sub(r'<(br|/p|/h\d|/li|/tr|/blockquote)[^>]*>', '\n', h)
    return re.sub(r'\n{3,}', '\n\n', html.unescape(re.sub(r'<[^>]+>', '', h))).strip()


def headings(h):
    """Give headings ids, and list them for the contents box."""
    toc, seen = [], {}

    def tag(m):
        words = html.unescape(re.sub(r'<sup>.*?</sup>|<[^>]+>', '', m[2])).strip()      # note numbers stay out of the contents
        s = slugify(words) or 'section'
        seen[s] = seen.get(s, 0) + 1
        s = s if seen[s] == 1 else f'{s}-{seen[s]}'
        toc.append((s, words))
        return f'<h{m[1]} id="{s}">{m[2]}</h{m[1]}>'
    return re.sub(r'<h([23])>(.*?)</h\1>', tag, h, flags=re.S), toc


def section_info(folder):
    d = {'title': pretty(folder.name), 'about': '', 'empty': 'No texts here yet.', 'order': '50'}
    f = folder / '_section.txt'
    if f.exists():
        for line in decode(f.read_bytes()).splitlines():
            k, sep, v = line.partition(':')
            if sep and k.strip().lower() in d:
                d[k.strip().lower()] = v.strip()
    return d


def read_text(path, kind, section, folder):
    ext, side = path.suffix.lower(), path.with_name(path.stem + '.info.txt')
    d, body = {}, ''
    if ext in ('.txt', '.md'):
        raw = decode(path.read_bytes())
        d, body = ({}, raw) if side.exists() else split_details(raw)
        # a text that opens "Title: ..." without a sidecar has details; one with a sidecar is left exactly as sent
    elif ext == '.docx':
        try:
            h = from_docx(path)
        except Exception:
            raise Held('the Word document could not be opened. Save it again as .docx, or as .txt')
        d, body = ({}, h) if side.exists() else docx_details(h)
    if side.exists():
        d = split_details(decode(side.read_bytes()))[0]
    if ext == '.pdf' and not d:
        raise Held(f'a PDF needs its details in a file beside it called "{side.name}"')
    if not d:
        raise Held(f'it has no details at the top (Title, Rights and so on). Add them, or put them in "{side.name}" beside it')

    coming = d.get('status', '').lower() in ('coming', 'coming soon', 'under curation')
    need = ['title'] if coming else ['title', 'source', 'rights'] if kind == 'sourced' else ['title', 'author', 'rights']
    missing = [n.capitalize() for n in need if not d.get(n)]
    if missing:
        raise Held('missing: ' + ', '.join(missing))
    if not coming:
        if not RIGHTS.match(d['rights']):
            raise Held(f'Rights says "{d["rights"]}". It has to start with Public domain, CC0, CC BY, CC BY-SA, Original or By permission')
        if kind == 'sourced' and re.match('public domain', d['rights'], re.I) and not d.get('translator'):
            raise Held('Rights says Public domain, so name the Translator (with the year it was published), or write "Translator: none" for a text in its original language')
        if d.get('order') and not d['order'].isdigit():
            raise Held('Order has to be a whole number')
        body = clean({'.txt': lambda: from_txt(body, d.get('layout', '').lower()), '.md': lambda: from_md(body),
                      '.docx': lambda: body, '.pdf': lambda: ''}[ext]())
        if ext != '.pdf' and len(plain(body)) < 2:
            raise Held('it has details but no text under them')
    body, toc = headings(body) if not coming else ('', [])
    slug = slugify(path.stem)
    if not slug:
        raise Held('its file name needs some letters or numbers in it')
    rel = path.relative_to(folder)
    group = ' · '.join(pretty(p) for p in rel.parts[:-1])
    return {**d, 'slug': slug, 'kind': kind, 'section': section['title'], 'sid': section['id'], 'group': group, 'coming': coming,
            'html': body, 'toc': toc, 'plain': plain(body), 'path': path, 'ext': ext, 'order': int(d['order']) if d.get('order') else 999}


def collect():
    sections, held, slugs = [], [], {}
    for kind in KINDS:
        base = TEXTS / kind
        for folder in sorted(p for p in base.iterdir() if p.is_dir()) if base.exists() else []:
            s = section_info(folder)
            s.update(id=slugify(folder.name), folder=folder.name, kind=kind, texts=[])
            for path in sorted(folder.rglob('*')):
                name = path.relative_to(TEXTS).as_posix()
                if path.is_dir() or path.name.startswith(('.', '_', '~$')) or path.name.endswith('.info.txt') or path.name.upper() == 'README.MD':
                    continue
                try:
                    if path.suffix.lower() not in TYPES:
                        raise Held(f'{path.suffix or "a file with no ending"} isn\'t a type the Archive can read. Use .txt, .md, .docx or .pdf')
                    t = read_text(path, kind, s, folder)
                    if t['slug'] in slugs:
                        raise Held(f'its web address would be the same as {slugs[t["slug"]]}. Rename one of them')
                    slugs[t['slug']] = name
                    s['texts'].append(t)
                except Held as e:
                    held.append((name, str(e)))
            s['texts'].sort(key=lambda t: (t['group'], t['order'], re.sub(r'^(the|a|an) ', '', t['title'].lower())))
            sections.append(s)
        for stray in sorted(base.glob('*.*')) if base.exists() else []:
            if stray.is_file() and not stray.name.startswith(('.', '_')) and stray.name.upper() != 'README.MD':
                held.append((stray.relative_to(TEXTS).as_posix(), 'it isn\'t inside a section folder'))
    # an empty shelf of sourced texts stays off the site until it has something on it; empty submission shelves invite writers
    sections = [s for s in sections if s['texts'] or s['kind'] == 'submitted']
    sections.sort(key=lambda s: (list(KINDS).index(s['kind']), int(s['order']) if s['order'].isdigit() else 50, s['title']))
    return sections, held


# ---- pages ----
def meta_line(t):
    bits = [t.get('author') and ('By ' + t['author'] if t['kind'] == 'submitted' else t['author']), t.get('codex'), t.get('date'),
            t.get('translator') and t['translator'].lower() != 'none' and 'Trans. ' + t['translator'], t.get('tradition')]
    return ' · '.join(esc(b) for b in bits if b)


def entry(t, root):
    about = f'<div class="text-about">{esc(t["about"])}</div>' if t.get('about') else ''
    if t['coming']:
        title, act = esc(t['title']), '<span class="btn is-off">Coming soon</span>'
    else:
        url = f'{root}texts/{t["slug"]}/'
        title = f'<a href="{url}">{esc(t["title"])}</a>'
        act = (f'<a href="{url}" class="btn" aria-label="Read {esc(t["title"])}">Read</a>'
               f'<a href="{url}{file_name(t)}" class="btn btn-dark" download aria-label="Download {esc(t["title"])}">Download</a>')
    find = esc(' '.join(str(t.get(k, '')) for k in ('title', 'author', 'translator', 'tradition', 'codex', 'about', 'language', 'section', 'group')).lower())
    return (f'<div class="text-entry" data-slug="{t["slug"]}" data-find="{find}"><div><div class="text-title">{title}</div>'
            f'<div class="text-meta">{meta_line(t)}</div>{about}</div><div class="text-actions">{act}</div></div>')


def file_name(t):
    return t['slug'] + t['ext']


def section_html(s, root):
    out = [f'<section class="shelf" id="{s["id"]}"><h2>{esc(s["title"])}</h2>']
    if s['about']:
        out.append(f'<p class="shelf-about">{esc(s["about"])}</p>')
    if s['texts']:
        group = None
        for t in s['texts']:
            if t['group'] != group:
                group = t['group']
                if group:
                    out.append(f'<h3 class="shelf-group">{esc(group)}</h3>')
            out.append(entry(t, root))
    else:
        out.append(f'<div class="empty-state"><span aria-hidden="true">— ✦ —</span>{esc(s["empty"])}</div>')
    return '\n'.join(out + ['</section>'])


def page(template, out, root, title, **parts):
    base = Template((SITE / 'base.html').read_text('utf-8'))
    body = Template((SITE / template).read_text('utf-8')).substitute(root=root, **parts)
    p = OUT / out
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(base.substitute(root=root, title=esc(title), body=body, home=URL, share=esc(title.split(' | ')[0]),
        address=URL + re.sub(r'index\.html$', '', out), description=esc(parts.get('description', '') or
        'A neutral, freely available repository of Gnostic records, ancient and modern.')), 'utf-8')


def text_page(t, before, after):
    rows = [('By', t.get('author')), ('Codex', t.get('codex')), ('Date', t.get('date')), ('Language', t.get('language')),
            ('Translator', None if t.get('translator', '').lower() == 'none' else t.get('translator')), ('Tradition', t.get('tradition')),
            ('Source', t.get('source')), ('Rights', t.get('rights')), ('Added', t.get('added'))]
    link = lambda v: re.sub(r'(https?://[^\s<]+[^\s<.,)])', r'<a href="\1">\1</a>', esc(v))
    details = ''.join(f'<dt>{k}</dt><dd>{link(v)}</dd>' for k, v in rows if v)
    toc = '' if len(t['toc']) < 3 else ('<details class="contents"><summary>Contents</summary><ol>' +
          ''.join(f'<li><a href="#{i}">{esc(w)}</a></li>' for i, w in t['toc']) + '</ol></details>')
    body = t['html'] or '<p>This record is kept as a PDF. Use the button above to open it.</p>'
    downloads = f'<a class="btn btn-dark" href="{file_name(t)}" {"" if t["ext"] == ".pdf" else "download"}>{"Open the PDF" if t["ext"] == ".pdf" else "Download (" + t["ext"] + ")"}</a>'
    if t['ext'] in ('.docx', '.md'):
        downloads += f'<a class="btn btn-dark" href="{t["slug"]}.txt" download>Plain text</a>'
    near = lambda x, rel, arrow: f'<a rel="{rel}" href="../{x["slug"]}/">{arrow[0]}{esc(x["title"])}{arrow[1]}</a>' if x else '<span></span>'
    page('text.html', f'texts/{t["slug"]}/index.html', '../../', f'{t["title"]} | The Pleroma Archive', name=esc(t['title']), sid=t['sid'],
         section=esc(t['section']), meta=meta_line(t), about=f'<p class="section-note">{esc(t["about"])}</p>' if t.get('about') else '',
         details=details, contents=toc, text=body, downloads=downloads, prev=near(before, 'prev', ('← ', '')), next=near(after, 'next', ('', ' →')),
         description=t.get('about', ''))
    d = OUT / 'texts' / t['slug']
    if t['ext'] in ('.txt', '.md', '.docx'):
        head = '\n'.join(f'{k}: {v}' for k, v in [('Title', t['title'])] + rows if v) + '\nFrom: The Pleroma Archive\n\n'
        (d / (t['slug'] + '.txt')).write_text(head + t['plain'] + '\n', 'utf-8')
    if t['ext'] != '.txt':
        shutil.copyfile(t['path'], d / file_name(t))


def build():
    shutil.rmtree(OUT, ignore_errors=True)
    OUT.mkdir()
    sections, held = collect()
    for f in ('site.css', 'library.js', 'submit.js', 'seal.jpg', 'preview.jpg'):
        shutil.copyfile(SITE / f, OUT / f)
    (OUT / '.nojekyll').touch()

    def row(s):
        live, coming = sum(not t['coming'] for t in s['texts']), sum(t['coming'] for t in s['texts'])
        status = f'<a href="library.html#{s["id"]}" class="btn">{live} text{"" if live == 1 else "s"}</a>' if live else (
            f'<a href="library.html#{s["id"]}" class="btn is-soft">{coming} coming</a>' if coming else
            '<span class="status-pending">' + ('Under curation' if s['kind'] == 'sourced' else 'Open for submissions') + '</span>')
        return f'<tr><td>{esc(s["title"])}</td><td>{esc(s["about"])}</td><td>{status}</td></tr>'
    directory = ''.join(f'<tbody><tr class="kind"><th colspan="3" scope="colgroup">{esc(label)}</th></tr>' +
                        ''.join(row(s) for s in sections if s['kind'] == k) + '</tbody>' for k, label in KINDS.items())
    shelves = lambda k: '\n<div class="ornament" aria-hidden="true">— ✦ —</div>\n'.join(section_html(s, '') for s in sections if s['kind'] == k)
    page('home.html', 'index.html', '', 'The Pleroma Archive | Neutral Repository of Gnosis', directory=directory)
    page('library.html', 'library.html', '', 'Library | The Pleroma Archive', shelves=shelves('sourced') +
         '\n<div class="ornament" aria-hidden="true">— ✦ —</div>\n' + shelves('submitted'))
    page('restored.html', 'restored.html', '', 'Restored Texts | The Pleroma Archive', shelves=shelves('sourced'))
    page('community.html', 'user-submission.html', '', 'Community Submissions | The Pleroma Archive', shelves=shelves('submitted'))
    page('submit.html', 'submissions.html', '', 'Submit a Record | The Pleroma Archive', form_url=esc(FORM_URL),
         options=''.join(f'<option value="{esc(s["folder"])}">{esc(s["title"])}</option>' for s in sections if s['kind'] == 'submitted'))
    for name, title in (('privacy', 'Privacy'), ('terms', 'Terms & Copyright'), ('submission-terms', 'Submission Terms'), ('accessibility', 'Accessibility')):
        page(f'{name}.html', f'{name}.html', '', f'{title} | The Pleroma Archive')
    # GitHub shows 404.html at any address that doesn't exist, however deep, so its links are full addresses
    page('404.html', '404.html', URL, 'Page not found | The Pleroma Archive')
    (OUT / 'library').mkdir()      # the old address of the restored texts
    (OUT / 'library/restored.html').write_text('<!DOCTYPE html><meta charset="utf-8"><title>Moved</title>'
        '<meta http-equiv="refresh" content="0; url=../restored.html"><a href="../restored.html">Restored Texts</a>\n', 'utf-8')
    for s in sections:
        live = [t for t in s['texts'] if not t['coming']]
        for i, t in enumerate(live):
            text_page(t, live[i - 1] if i else None, live[i + 1] if i + 1 < len(live) else None)
    texts = [t for s in sections for t in s['texts'] if not t['coming']]
    keep = ('title', 'author', 'translator', 'date', 'language', 'codex', 'tradition', 'source', 'rights', 'about', 'added', 'kind', 'section')
    (OUT / 'catalogue.json').write_text(json.dumps([{**{k: t[k] for k in keep if t.get(k)}, 'url': f'texts/{t["slug"]}/'} for t in texts], ensure_ascii=False, indent=1), 'utf-8')
    (OUT / 'search.json').write_text(json.dumps({t['slug']: re.sub(r'\s+', ' ', t['plain']) for t in texts}, ensure_ascii=False), 'utf-8')
    addresses = ['', 'library.html', 'restored.html', 'user-submission.html', 'submissions.html', 'privacy.html', 'terms.html',
                 'submission-terms.html', 'accessibility.html'] + [f'texts/{t["slug"]}/' for t in texts]
    (OUT / 'sitemap.xml').write_text('<?xml version="1.0" encoding="UTF-8"?>\n<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">\n' +
                                     ''.join(f'<url><loc>{URL}{a}</loc></url>\n' for a in addresses) + '</urlset>\n', 'utf-8')
    (OUT / 'robots.txt').write_text(f'User-agent: *\nAllow: /\n\nSitemap: {URL}sitemap.xml\n', 'utf-8')
    return sections, held


if __name__ == '__main__':
    sections, held = build()
    n = sum(not t['coming'] for s in sections for t in s['texts'])
    lines = [f'**{n} published** in {len(sections)} sections.']
    if held:
        lines += ['', f'**{len(held)} held back, not on the site:**', ''] + [f'- `{name}`: {why}.' for name, why in held]
    report = '\n'.join(lines)
    print(report)
    if os.environ.get('GITHUB_STEP_SUMMARY'):
        with open(os.environ['GITHUB_STEP_SUMMARY'], 'a', encoding='utf-8') as f:
            f.write(report + '\n')
    sys.exit(1 if held and '--strict' in sys.argv else 0)
