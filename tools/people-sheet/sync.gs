/**
 * @OnlyCurrentDoc
 * Evanseck lab website -> this Google Sheet.
 * Paste into Extensions > Apps Script, press Save, choose "setup" and press Run once.
 *
 * Every hour it reads what the website shows and
 *   - adds new members, graduates and collaborators as new rows at the bottom of their tab;
 *   - updates a cell when it was changed on the website and nobody has changed it here since.
 * It never deletes a row and never overwrites something typed here.
 * (The other direction, sheet to website, is done by the website itself.)
 */
const SITE = 'https://evanseck.github.io/evanseck-lab-website/people-list.json';

// tab -> headings: field of the website's list. "info" columns are only for reference and always follow the website.
const TABS = {
  current: { tab: 'Current members', cols: { 'Name': 'name', 'Bio': 'bio', 'Email': 'email' }, info: { 'Role now': 'role' } },
  members: { tab: 'Former members',
             cols: { 'Name': 'name', 'Current position': 'now', 'More about them': 'story', 'Web link': 'website' },
             info: { 'Degree and year': 'degree' } },
  collaborators: { tab: 'Collaborators',
             cols: { 'Show on website': 'show', 'Research area': 'area', 'Name': 'name', 'Affiliation': 'affiliation', 'Web link': 'url' },
             info: {} },
};

function setup() {
  ScriptApp.getProjectTriggers().forEach(t => ScriptApp.deleteTrigger(t));
  ScriptApp.newTrigger('sync').timeBased().everyHours(1).create();
  sync();
}

function sync() {
  const lock = LockService.getDocumentLock();
  if (!lock.tryLock(10000)) return;
  try {
    const res = UrlFetchApp.fetch(SITE + '?t=' + Date.now(), { muteHttpExceptions: true });
    if (res.getResponseCode() !== 200) { console.log('Website list not available: ' + res.getResponseCode()); return; }
    const site = JSON.parse(res.getContentText());
    const store = PropertiesService.getDocumentProperties();
    const last = store.getProperties();                 // what the website showed at the previous run
    const next = {};
    Object.keys(TABS).forEach(key => syncTab(key, site[key] || [], last, next));
    if (Object.keys(next).length) store.setProperties(next);
  } finally {
    lock.releaseLock();
  }
}

function clean(v) { return String(v == null ? '' : v).replace(/\s+/g, ' ').trim(); }
function text(v) { return String(v == null ? '' : v).trim(); }          // keeps the paragraphs of a bio
function same(a, b) { const f = v => (clean(v) === '-' ? '' : clean(v)); return f(a) === f(b); }
function nameKey(v) {
  return clean(v).normalize('NFKD').replace(/[\u0300-\u036f]/g, '').toLowerCase().replace(/[^a-z]+/g, ' ').trim();
}

function syncTab(key, entries, last, next) {
  const conf = TABS[key];
  const sheet = SpreadsheetApp.getActiveSpreadsheet().getSheetByName(conf.tab);
  if (!sheet || !entries.length) return;
  const values = sheet.getDataRange().getValues();
  const head = values[0].map(clean);
  const all = Object.assign({}, conf.cols, conf.info);
  if (Object.keys(all).some(h => head.indexOf(h) < 0)) { console.log(conf.tab + ': a heading is missing'); return; }
  const at = h => head.indexOf(h);
  const nameCol = at('Name'), areaCol = at('Research area');
  let end = 1;                                          // the first free row, as an index into values
  values.forEach((r, i) => { if (i && clean(r[nameCol])) end = i + 1; });

  entries.forEach(e => {
    const id = key + '|' + (e.area ? clean(e.area).toLowerCase() + '|' : '') + nameKey(e.name);
    const now = {};
    Object.keys(conf.cols).forEach(h => { now[conf.cols[h]] = clean(e[conf.cols[h]]); });
    const before = last[id] ? JSON.parse(last[id]) : null;
    let row = -1;
    for (let i = 1; i < values.length && row < 0; i++) {
      if (nameKey(values[i][nameCol]) !== nameKey(e.name)) continue;
      const area = areaCol < 0 ? '' : clean(values[i][areaCol]).toLowerCase();
      if (areaCol < 0 || area === clean(e.area).toLowerCase() || area === 'both') row = i;
    }
    if (row < 0) {
      // Not in the sheet. Seen before means somebody deleted the row here on purpose: leave it out.
      // Collaborators set to No are not worth a new row.
      if (!before && e.show !== 'No') {
        const line = head.map(h => (all[h] ? text(e[all[h]]) : ''));
        const range = sheet.getRange(end + 1, 1, 1, head.length);
        if (end > 1) sheet.getRange(end, 1, 1, head.length).copyTo(range, SpreadsheetApp.CopyPasteType.PASTE_FORMAT, false);
        range.setValues([line]);
        values[end] = line;
        end++;
      }
    } else {
      const both = areaCol >= 0 && clean(values[row][areaCol]).toLowerCase() === 'both';
      if (before && !both) {
        Object.keys(conf.cols).forEach(h => {
          const f = conf.cols[h];
          if (f === 'name' || f === 'area' || same(now[f], before[f])) return;
          const cell = sheet.getRange(row + 1, at(h) + 1);
          if (same(cell.getValue(), before[f])) cell.setValue(text(e[f]));      // unchanged here: follow the website
        });
      }
      Object.keys(conf.info).forEach(h => {
        const v = clean(e[conf.info[h]]);
        if (v && clean(values[row][at(h)]) !== v) sheet.getRange(row + 1, at(h) + 1).setValue(v);
      });
    }
    const state = JSON.stringify(now);
    if (last[id] !== state) next[id] = state;
  });
}
