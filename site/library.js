/* Library search. Titles and details are matched straight away; the words of the
   texts are fetched the first time someone searches. Without JavaScript the full
   list still shows and only the search box does nothing. */
(() => {
  const box = document.getElementById('q'), found = document.getElementById('found');
  if (!box) return;
  const fold = s => s.normalize('NFD').replace(/[\u0300-\u036f]/g, '').replace(/[‘’]/g, "'").toLowerCase();
  const entries = [...document.querySelectorAll('.text-entry')].map(el => ({ el, find: fold(el.dataset.find), slug: el.dataset.slug }));
  let texts = null, asked = false;

  function snippet(text, word) {
    let at = text.toLowerCase().indexOf(word), len = word.length;
    if (at < 0) return null;
    const from = Math.max(0, at - 70), p = document.createElement('div'), m = document.createElement('mark');
    p.className = 'text-hit';
    m.textContent = text.slice(at, at + len);
    p.append((from ? '… ' : '') + text.slice(from, at), m, text.slice(at + len, at + len + 90) + ' …');
    return p;
  }
  function show() {
    const words = fold(box.value.trim()).split(/\s+/).filter(Boolean);
    let n = 0;
    entries.forEach(e => {
      const body = texts && texts[e.slug] || null;
      const ok = words.every(w => e.find.includes(w) || (body && body.fold.includes(w)));
      e.el.hidden = !ok;
      if (ok) n++;
      const old = e.el.querySelector('.text-hit');
      if (old) old.remove();
      const inText = words.find(w => !e.find.includes(w));
      if (ok && inText && body) { const s = snippet(body.text, inText); if (s) e.el.firstElementChild.append(s); }
    });
    document.querySelectorAll('.shelf').forEach(s => { s.hidden = words.length > 0 && !s.querySelector('.text-entry:not([hidden])'); });
    document.querySelectorAll('.shelf-group').forEach(g => { g.hidden = words.length > 0; });
    document.querySelectorAll('.ornament').forEach(o => { o.hidden = words.length > 0; });
    found.textContent = !words.length ? '' : n ? `${n} record${n === 1 ? '' : 's'} found` : 'Nothing found. Try fewer or simpler words.';
  }
  async function load() {
    if (asked) return;
    asked = true;
    try {
      const j = await (await fetch('search.json')).json();
      texts = Object.fromEntries(Object.entries(j).map(([k, t]) => [k, { text: t, fold: fold(t) }]));
      show();
    } catch (e) { asked = false; }
  }
  box.addEventListener('focus', load);
  box.addEventListener('input', () => { load(); show(); });
  if (box.value) { load(); show(); }
})();
