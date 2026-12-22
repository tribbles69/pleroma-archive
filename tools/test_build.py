"""python3 tools/test_build.py — builds a throwaway archive and checks what is published and what is held back."""
import json, sys, tempfile, zipfile
from pathlib import Path
sys.path.insert(0, str(Path(__file__).parent))
import build as b

tmp = Path(tempfile.mkdtemp())
b.TEXTS, b.OUT = tmp / 'texts', tmp / 'site'


def put(name, data):
    p = b.TEXTS / name
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_bytes(data if isinstance(data, bytes) else data.encode())


def docx(name, paras):
    body = ''.join('<w:p>' + (f'<w:pPr><w:pStyle w:val="{s}"/></w:pPr>' if s else '') + f'<w:r><w:t>{t}</w:t></w:r></w:p>' for s, t in paras)
    W = 'http://schemas.openxmlformats.org/wordprocessingml/2006/main'
    p = b.TEXTS / name
    p.parent.mkdir(parents=True, exist_ok=True)
    with zipfile.ZipFile(p, 'w') as z:
        z.writestr('[Content_Types].xml', '<Types xmlns="http://schemas.openxmlformats.org/package/2006/content-types"><Default Extension="rels" ContentType="application/vnd.openxmlformats-package.relationships+xml"/><Override PartName="/word/document.xml" ContentType="application/vnd.openxmlformats-officedocument.wordprocessingml.document.main+xml"/></Types>')
        z.writestr('_rels/.rels', '<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships"><Relationship Id="r" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/officeDocument" Target="word/document.xml"/></Relationships>')
        z.writestr('word/document.xml', f'<w:document xmlns:w="{W}"><w:body>{body}</w:body></w:document>')


SRC = 'Source: Test edition, 1906\nRights: Public domain\nTranslator: A. Scholar (1906)\n'
SUB = 'Author: Test Writer\nRights: By permission of the author\n'
# published
put('sourced/nag/The Test Gospel.txt', f'Title: The Test Gospel\n{SRC}\nA first paragraph that an editor has wrapped onto\nseveral lines, each of them quite long, as old books do it.\n\nShort line\nanother line\n')
put('sourced/nag/codex-ii/Nested.md', f'---\nTitle: Nested & "Quoted"\n{SRC}---\n\n# One\n\nText with *emphasis*.\n\n## Two\n\nMore.\n\n## Two\n\nAgain.\n')
put('sourced/nag/soon.txt', 'Title: Not Yet\nStatus: coming\n')
put('submitted/poems/evil.md', f'Title: <script>alert(1)</script>\n{SUB}\nHello <script>alert(2)</script><img src=x onerror=alert(3)> [link](javascript:alert(4)) <b onclick="x()">bold</b>\n')
put('submitted/poems/windows.txt', f'Title: Windows File\r\n{SUB}\r\nIt’s “quoted” – café\r\n'.encode('cp1252'))
put('submitted/poems/utf16.txt', f'Title: Notepad Unicode\n{SUB}\nⲡⲣⲱⲙⲉ\n'.encode('utf-16'))
docx('submitted/poems/Word Poem.docx', [('', 'Title: Word Poem'), ('', 'By: Test Writer'), ('', 'Rights: By permission'), ('Heading1', 'Part one'), ('', 'Words from Word.')])
docx('submitted/poems/sent-as-is.docx', [('', 'Title: this line belongs to the poem'), ('', 'Second line.')])
put('submitted/poems/sent-as-is.info.txt', f'Title: Sent As Is\n{SUB}')
put('submitted/poems/scan.pdf', b'%PDF-1.4 test')
put('submitted/poems/scan.info.txt', f'Title: A Scan\n{SUB}')
# held back
put('sourced/nag/no-details.txt', 'Just some text.\n')
put('sourced/nag/no-rights.txt', 'Title: X\nSource: Y\n\nText\n')
put('sourced/nag/modern.txt', 'Title: Modern\nSource: A 2007 edition\nRights: Copyright HarperOne\nTranslator: Someone\n\nText\n')
put('sourced/nag/pd-no-translator.txt', 'Title: Claimed\nSource: Web\nRights: Public domain\n\nText\n')
put('sourced/nag/typo.txt', f'Title: Typo\n{SRC}Rihgts: oops\n\nText\n')
put('sourced/nag/empty.txt', f'Title: Empty\n{SRC}\n')
put('submitted/poems/the test gospel.txt', f'Title: Same address\n{SUB}\nText\n')
put('submitted/poems/lonely.pdf', b'%PDF')
put('submitted/poems/photo.jpg', b'x')
put('submitted/poems/broken.docx', b'not a zip')
put('submitted/stray.txt', f'Title: Stray\n{SUB}\nText\n')

put('sourced/bare-shelf/_section.txt', 'Title: Bare Shelf\n')
put('submitted/open-shelf/_section.txt', 'Title: Open Shelf\n')
sections, held = b.build()
live = {t['slug']: t for s in sections for t in s['texts'] if not t['coming']}
why = dict(held)
site = lambda p: (b.OUT / p).read_text('utf-8')
want_held = {'no-details.txt', 'no-rights.txt', 'modern.txt', 'pd-no-translator.txt', 'typo.txt', 'empty.txt', 'the test gospel.txt', 'lonely.pdf', 'photo.jpg', 'broken.docx', 'stray.txt'}
checks = {
    'the right texts are published': set(live) == {'the-test-gospel', 'nested', 'evil', 'windows', 'utf16', 'word-poem', 'sent-as-is', 'scan'},
    'the right texts are held back': {Path(n).name for n in why} == want_held,
    'held-back text is nowhere on the site': not any('HarperOne' in f.read_text('utf-8', 'ignore') or 'A 2007 edition' in f.read_text('utf-8', 'ignore') for f in b.OUT.rglob('*') if f.is_file()),
    'wrapped lines are joined': 'wrapped onto several lines' in site('texts/the-test-gospel/index.html'),
    'verse keeps its breaks': 'Short line<br>another line' in site('texts/the-test-gospel/index.html'),
    'no script gets through': not any(x in site('texts/evil/index.html') for x in ('<script>alert', 'onerror', 'javascript:', 'onclick')),
    'a title is escaped in the list': '<script>alert' not in site('library.html'),
    'Windows characters survive': 'It’s “quoted” – café' in site('texts/windows/index.html'),
    'Coptic survives': 'ⲡⲣⲱⲙⲉ' in site('texts/utf16/index.html'),
    'Word details are read and removed': live['word-poem']['author'] == 'Test Writer' and 'Rights:' not in live['word-poem']['html'] and 'Words from Word.' in live['word-poem']['html'],
    'a sidecar leaves the text untouched': 'this line belongs to the poem' in live['sent-as-is']['html'],
    'contents have unique links': [i for i, _ in live['nested']['toc']] == ['one', 'two', 'two-2'],
    'subfolders become groups': live['nested']['group'] == 'Codex II',
    'coming texts have no page': not (b.OUT / 'texts/soon').exists() and 'Not Yet' in site('library.html'),
    'originals and plain text download': (b.OUT / 'texts/word-poem/word-poem.docx').exists() and (b.OUT / 'texts/word-poem/word-poem.txt').exists() and (b.OUT / 'texts/scan/scan.pdf').exists(),
    'the missing-page screen links by full address': f'href="{b.URL}library.html"' in site('404.html') and f'href="{b.URL}site.css"' in site('404.html'),
    'every page links to the policies': all('privacy.html"' in f.read_text('utf-8') for f in b.OUT.rglob('*.html') if f.parent.name != 'library'),
    'the sitemap lists published texts only': 'texts/nested/' in site('sitemap.xml') and 'texts/soon/' not in site('sitemap.xml'),
    'an empty sourced shelf is hidden': 'Bare Shelf' not in site('library.html') + site('index.html') + site('restored.html'),
    'an empty submission shelf still shows': 'Open Shelf' in site('user-submission.html'),
    'every page can be shared with a picture': all(f'og:image" content="{b.URL}preview.jpg"' in f.read_text('utf-8') for f in b.OUT.rglob('*.html') if f.parent.name != 'library') and (b.OUT / 'preview.jpg').exists(),
    'a text is shared under its own title and address': 'og:title" content="The Test Gospel"' in site('texts/the-test-gospel/index.html') and f'og:url" content="{b.URL}texts/the-test-gospel/"' in site('texts/the-test-gospel/index.html'),
    'catalogue lists every text': len(json.loads(site('catalogue.json'))) == 8,
}
for name, ok in checks.items():
    print('ok  ' if ok else 'FAIL', name)
if not all(checks.values()):
    print(sorted(live), held, sep='\n')
sys.exit(0 if all(checks.values()) else 1)
