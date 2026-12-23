/**
 * @OnlyCurrentDoc
 * Evanseck lab website -> this Google Sheet.
 * Paste into Extensions > Apps Script, press Save, choose "setup" and press Run once.
 *
 * Every hour it reads what the website shows and
 *   - adds new members, graduates, collaborators and research subtopics as new rows at the bottom of their tab;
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
  // This tab is made by the helper itself the first time.
  research: { tab: 'Research', main: 'Title',
             cols: { 'Show on website': 'show', 'Title': 'title', 'Description': 'text', 'Keywords for papers': 'keywords' },
             info: { 'Code': 'code', 'Research area': 'area' },
             make: { heads: ['Code', 'Research area', 'Show on website', 'Title', 'Description', 'Keywords for papers'],
                     widths: [60, 190, 120, 280, 640, 340], fixed: 1, lists: { 'Show on website': ['Yes', 'No'] } } },
};
const RESEARCH_HELP = [
  ['Research tab', true],
  ['Change a subtopic\'s title or description. In the description, start a new paragraph with Ctrl+Enter (Mac: Command+Enter).', false],
  ['To take a subtopic off the website, choose No in the "Show on website" column. Please do not delete the row.', false],
  ['To add a subtopic, use the next empty row: choose the research area and type a title. Leave Code empty; it fills in by itself. If you leave the description empty, the website says "Description coming soon."', false],
  ['Keywords for papers: a new paper is listed under a subtopic when its title contains one of these words. Separate them with semicolons.', false],
];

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
    if ((site.research || []).length) makeResearchTab(site.research);
    Object.keys(TABS).forEach(key => syncTab(key, site[key] || [], last, next));
    if (Object.keys(next).length) store.setProperties(next);
  } finally {
    lock.releaseLock();
  }
}

function makeResearchTab(entries) {
  const book = SpreadsheetApp.getActiveSpreadsheet(), conf = TABS.research, make = conf.make;
  if (book.getSheetByName(conf.tab)) return;
  const sheet = book.insertSheet(conf.tab, book.getSheets().length), n = make.heads.length;
  sheet.getRange(1, 1, 1, n).setValues([make.heads]).setBackground('#1C1F24').setFontColor('#FFFFFF').setFontWeight('bold');
  sheet.getRange(1, 1, 60, n).setFontFamily('Arial').setVerticalAlignment('top').setWrap(true);
  sheet.getRange(2, 1, 59, make.fixed).setBackground('#F1F2F4');
  sheet.getRange(2, make.fixed + 1, 59, n - make.fixed).setBackground('#FFF9E0');
  make.widths.forEach((w, i) => sheet.setColumnWidth(i + 1, w));
  sheet.setFrozenRows(1);
  const lists = Object.assign({ 'Research area': entries.map(e => e.area).filter((a, i, all) => all.indexOf(a) === i) }, make.lists);
  Object.keys(lists).forEach(h => sheet.getRange(2, make.heads.indexOf(h) + 1, 59, 1).setDataValidation(
    SpreadsheetApp.newDataValidation().requireValueInList(lists[h], true).build()));
  const help = book.getSheetByName('How to use');
  if (help) {
    const row = help.getLastRow() + 2;
    RESEARCH_HELP.forEach((h, i) => help.getRange(row + i, 1).setValue(h[0]).setWrap(true).setFontFamily('Arial')
      .setFontSize(h[1] ? 12 : 11).setFontWeight(h[1] ? 'bold' : 'normal'));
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
  const byCode = !!conf.info['Code'];
  const nameCol = at(conf.main || 'Name'), areaCol = at('Research area'), codeCol = at('Code');
  const label = e => (byCode ? e.title : e.name);
  let end = 1;                                          // the first free row, as an index into values
  values.forEach((r, i) => { if (i && clean(r[nameCol])) end = i + 1; });

  entries.forEach(e => {
    const id = key + '|' + (byCode ? e.code : (e.area ? clean(e.area).toLowerCase() + '|' : '') + nameKey(e.name));
    const now = {};
    Object.keys(conf.cols).forEach(h => { now[conf.cols[h]] = clean(e[conf.cols[h]]); });
    const before = last[id] ? JSON.parse(last[id]) : null;
    let row = -1;
    for (let i = 1; i < values.length && row < 0; i++) {
      if (byCode && clean(values[i][codeCol])) {
        if (clean(values[i][codeCol]).toLowerCase() === e.code) row = i;
        continue;
      }
      if (nameKey(values[i][nameCol]) !== nameKey(label(e))) continue;
      const area = areaCol < 0 ? '' : clean(values[i][areaCol]).toLowerCase();
      if (areaCol < 0 || area === clean(e.area).toLowerCase() || area === 'both') row = i;
    }
    if (row < 0) {
      // Not in the sheet. Seen before means somebody deleted the row here on purpose: leave it out.
      // Collaborators set to No are not worth a new row.
      if (!before && (byCode || e.show !== 'No')) {
        const line = head.map(h => (all[h] ? text(e[all[h]]) : ''));
        const range = sheet.getRange(end + 1, 1, 1, head.length);
        if (end > 1 && !byCode) sheet.getRange(end, 1, 1, head.length).copyTo(range, SpreadsheetApp.CopyPasteType.PASTE_FORMAT, false);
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
