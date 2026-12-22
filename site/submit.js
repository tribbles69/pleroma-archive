/* The form on Submit a Record. It sends to the script in tools/submission-form. Without JavaScript, or before the
   form has an address to send to, the page shows only how to submit by email. */
(() => {
  const form = document.getElementById('submit-form');
  if (!form || !form.dataset.url) return;
  const f = form.elements, says = document.getElementById('form-says'), button = form.querySelector('button');
  const MAX = 10 * 1024 * 1024, id = [...crypto.getRandomValues(new Uint8Array(16))].map(b => b.toString(16).padStart(2, '0')).join('');
  form.hidden = false;
  document.getElementById('by-email').open = false;

  const say = (words, field) => { says.textContent = words; if (field) field.focus(); };
  const base64 = file => new Promise((yes, no) => {
    const r = new FileReader();
    r.onload = () => yes(r.result.slice(r.result.indexOf(',') + 1));
    r.onerror = () => no(r.error);
    r.readAsDataURL(file);
  });
  f.file.addEventListener('change', () => {
    const file = f.file.files[0];
    if (!file) return;
    const wrong = !/\.(txt|md|docx|pdf)$/i.test(file.name) ? 'We can take .txt, .md, .docx and .pdf files.' : file.size > MAX ? 'That file is over 10 MB.' : !file.size ? 'That file is empty.' : '';
    if (wrong) f.file.value = '';
    say(wrong);
  });

  form.addEventListener('submit', async e => {
    e.preventDefault();
    const file = f.file.files[0], text = f.text.value.trim();
    if (!file && !text) return say('Please choose a file, or paste your text.', f.file);
    if (file && text) return say('Please send a file or pasted text, not both.', f.text);
    button.disabled = true;
    say('Sending. Please keep this page open.');
    try {
      const section = f.section.selectedOptions[0];
      const body = { id, title: f.title.value, name: f.name.value, email: f.email.value, section: section.value && section.text, folder: section.value, about: f.about.value,
        note: f.note.value, website: f.website.value, terms: form.dataset.terms,
        agree: { own: f.own.checked, age: f.age.checked, terms: f.terms.checked, beliefs: f.beliefs.checked } };
      if (file) body.file = { name: file.name, data: await base64(file) }; else body.text = text;
      // sent as plain text because Google's scripts can't answer the check that browsers make before sending JSON
      const answer = await (await fetch(form.dataset.url, { method: 'POST', body: JSON.stringify(body) })).json();
      if (!answer.ok) { say(answer.message + ' Nothing you typed has been lost.'); return; }
      const thanks = document.getElementById('form-thanks');
      document.getElementById('form-ref').textContent = answer.ref;
      form.hidden = true;
      thanks.hidden = false;
      thanks.focus();
    } catch (err) {
      say('We could not confirm that it arrived. Check your connection and press Send again. If it still fails, please send it by email.');
    } finally { button.disabled = false; }
  });
})();
