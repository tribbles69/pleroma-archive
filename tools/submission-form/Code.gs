/* The Pleroma Archive: receives the form on "Submit a Record".
   It runs in the Archive's own Google account. Each submission becomes a private Drive folder holding files that are
   ready to drop into texts/submitted/, a row in the "Submissions" sheet, and an email to the Archive.
   How to set it up: README.md, beside this file. */

var FOLDER = 'Pleroma Archive submissions';
var MAX_BYTES = 10 * 1024 * 1024;      // 10 MB, the same as in site/submit.js
var MAX_A_DAY = 40;                    // stops a spammer filling the Drive
var TYPES = { txt: 'text/plain', md: 'text/plain', pdf: 'application/pdf',
              docx: 'application/vnd.openxmlformats-officedocument.wordprocessingml.document' };
var COLUMNS = ['Received', 'Reference', 'Title', 'Published name', 'Email (private)', 'Section', 'Agreed: own work or permission',
               'Agreed: 18 or over, or parent has agreed', 'Agreed: submission terms', 'Agreed: publishing beliefs', 'Terms dated',
               'Note to the curator (private)', 'Folder', 'Outcome'];

/* Run this once by hand. It asks for permission, then makes the folder and the sheet. */
function setup() {
  var p = PropertiesService.getScriptProperties();
  if (p.getProperty('sheet')) return;
  var folder = DriveApp.createFolder(FOLDER);
  var book = SpreadsheetApp.create('Submissions');
  DriveApp.getFileById(book.getId()).moveTo(folder);
  var sheet = book.getSheets()[0];
  sheet.appendRow(COLUMNS);
  sheet.setFrozenRows(1);
  p.setProperties({ folder: folder.getId(), sheet: book.getId() });
}

function doGet() { return reply({ ok: true, message: 'The Pleroma Archive submission form is working.' }); }

function doPost(e) {
  var lock = LockService.getScriptLock();
  try {
    var d = check(JSON.parse(e.postData.contents));
    lock.waitLock(25000);
    var cache = CacheService.getScriptCache(), done = cache.get(d.id);
    if (done) return reply({ ok: true, ref: done });      // the same form sent twice
    var ref = save(d);
    cache.put(d.id, ref, 3600);
    return reply({ ok: true, ref: ref });
  } catch (err) {
    if (!err.sayIt) console.error(err);
    return reply({ ok: false, message: err.sayIt || 'Something went wrong at our end, and your work was not saved.' });
  } finally {
    lock.releaseLock();
  }
}

function reply(o) { return ContentService.createTextOutput(JSON.stringify(o)).setMimeType(ContentService.MimeType.JSON); }
function stop(message) { var e = new Error(message); e.sayIt = message; throw e; }
function line(v, max) { return String(v == null ? '' : v).replace(/[\u0000-\u001f\u007f\u2028\u2029]+/g, ' ').trim().slice(0, max); }

/* Nothing from the page is trusted: anyone can send anything to this address. */
function check(raw) {
  if (raw.website) stop('This looks like an automated message.');      // a box that people never see
  var d = { id: line(raw.id, 60), title: line(raw.title, 200), name: line(raw.name, 120), email: line(raw.email, 200), section: line(raw.section, 80),
            folder: /^[A-Za-z0-9-]{1,60}$/.test(raw.folder) ? raw.folder : '', about: line(raw.about, 400),
            note: String(raw.note || '').slice(0, 3000), terms: line(raw.terms, 40) };
  if (!d.id) stop('Please reload the page and try again.');
  if (!d.title) stop('Please give the title of the work.');
  if (!d.name) stop('Please give a name to publish under. It can be “Anonymous”.');
  if (!/^[^\s@,;<>]+@[^\s@,;<>]+\.[^\s@,;<>]+$/.test(d.email)) stop('Please check the email address.');
  if (!raw.agree || !['own', 'age', 'terms', 'beliefs'].every(function (k) { return raw.agree[k] === true; })) stop('Please tick all four boxes.');
  if (raw.file) {
    var m = /\.([a-z]+)$/i.exec(String(raw.file.name || ''));
    d.ext = m && m[1].toLowerCase();
    if (!d.ext || !Object.prototype.hasOwnProperty.call(TYPES, d.ext)) stop('We can take .txt, .md, .docx and .pdf files.');
    if (String(raw.file.data).length > MAX_BYTES * 1.4) stop('That file is over 10 MB.');
    d.bytes = Utilities.base64Decode(String(raw.file.data));
    if (!d.bytes.length) stop('That file is empty.');
    if (d.bytes.length > MAX_BYTES) stop('That file is over 10 MB.');
  } else {
    d.text = String(raw.text || '').replace(/\r\n?/g, '\n').trim();
    if (d.text.length < 2) stop('Please choose a file, or paste your text.');
    if (d.text.length > 2000000) stop('That text is too long to paste. Please send it as a file.');
  }
  return d;
}

function save(d) {
  setup();
  var p = PropertiesService.getScriptProperties(), now = new Date();
  var day = Utilities.formatDate(now, 'Europe/London', 'yyyy-MM-dd');
  var count = p.getProperty('day') === day ? Number(p.getProperty('count')) : 0;
  if (count >= MAX_A_DAY) stop('We have had more submissions today than the form can take.');
  var ref = 'PA-' + day.replace(/-/g, '') + '-' + ('0' + (count + 1)).slice(-2);

  var stem = d.title.normalize('NFKD').replace(/[\u0300-\u036f'’]/g, '').replace(/[^A-Za-z0-9]+/g, '-').replace(/^-+|-+$/g, '').toLowerCase().slice(0, 70).replace(/-+$/, '') || ref.toLowerCase();
  var details = ['Title: ' + d.title, 'Author: ' + d.name, 'Rights: By permission of the author'].concat(d.about ? ['About: ' + d.about] : []).join('\n') + '\n';
  var folder = DriveApp.getFolderById(p.getProperty('folder')).createFolder(ref + ' ' + d.title.slice(0, 80));
  if (d.bytes) {
    folder.createFile(Utilities.newBlob(d.bytes, TYPES[d.ext], stem + '.' + d.ext));
    folder.createFile(Utilities.newBlob(details, 'text/plain', stem + '.info.txt'));
  } else {
    folder.createFile(Utilities.newBlob(details + '\n' + d.text + '\n', 'text/plain', stem + '.txt'));
  }

  var cell = function (v) { return /^[=+\-@]/.test(v) ? "'" + v : v; };      // never let someone's words run as a formula
  SpreadsheetApp.openById(p.getProperty('sheet')).getSheets()[0].appendRow([Utilities.formatDate(now, 'Europe/London', 'yyyy-MM-dd HH:mm'), ref, cell(d.title),
    cell(d.name), cell(d.email), cell(d.section), 'Yes', 'Yes', 'Yes', 'Yes', cell(d.terms), cell(d.note), folder.getUrl(), 'To review']);
  p.setProperties({ day: day, count: String(count + 1) });

  try {      // the work is already safe if the email fails
    MailApp.sendEmail({ to: Session.getEffectiveUser().getEmail(), replyTo: d.email, subject: 'Archive submission ' + ref + ': ' + d.title,
      body: ['Title: ' + d.title, 'Name to publish: ' + d.name, 'Email (private): ' + d.email, 'Section: ' + (d.section || 'Not sure'),
        d.about ? 'About: ' + d.about : '', d.note ? '\nNote to you (private):\n' + d.note : '',
        '\nFiles: ' + folder.getUrl(), '\nAll four agreements were ticked. Reply to this email to answer the writer.',
        '\nTo publish it, check it, then put ' + (d.bytes ? 'both files' : 'the file') + ' from that folder into texts/submitted/' + (d.folder || '(your choice of section)') + '/ on GitHub.',
        d.ext === 'docx' || d.ext === 'pdf' ? 'If they chose a pseudonym, check the file’s properties for their real name first.' : ''].filter(String).join('\n') });
  } catch (err) { console.error(err); }
  return ref;
}
