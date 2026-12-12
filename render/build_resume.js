// Renders one version of profile/resume.json to an ATS-safe .docx.
// Usage: node render/build_resume.js <resume.json> <versionKey> <out.docx>
// Copyright (c) 2026 Kerk Gerald Quinamot. MIT License.
const fs = require('fs');
const { Document, Packer, Paragraph, TextRun, AlignmentType, LevelFormat, BorderStyle, TabStopType } = require('docx');

const [, , src, key, out] = process.argv;
const R = JSON.parse(fs.readFileSync(src, 'utf8'));
const V = (R.versions || []).find((v) => v.key === key);
if (!V) { console.error(`No version "${key}" in ${src}`); process.exit(2); }

const LETTER = R.paper === 'Letter';
const PAGE = LETTER ? { width: 12240, height: 15840 } : { width: 11906, height: 16838 };
const MARGIN = 720;
const RIGHT_TAB = PAGE.width - 2 * MARGIN;
const FONT = 'Arial', BODY = 21, ACCENT = '1F3864';

const run = (text, o = {}) => new TextRun({ text, font: FONT, size: BODY, ...o });
const section = (title) => new Paragraph({
  spacing: { before: 200, after: 80 }, keepNext: true,
  border: { bottom: { style: BorderStyle.SINGLE, size: 6, color: ACCENT, space: 2 } },
  children: [run(title.toUpperCase(), { bold: true, size: 22, color: ACCENT })],
});
const bullet = (text) => new Paragraph({ numbering: { reference: 'bullets', level: 0 }, spacing: { after: 30 }, children: [run(text)] });
const line = (text, o = {}) => new Paragraph({ spacing: { after: 30 }, children: [run(text, o)] });
const has = (a) => Array.isArray(a) && a.length > 0;

const C = R.contact || {};
const children = [
  new Paragraph({ alignment: AlignmentType.CENTER, spacing: { after: 20 }, children: [run(C.name || '', { bold: true, size: 36, color: ACCENT })] }),
  new Paragraph({ alignment: AlignmentType.CENTER, spacing: { after: 40 }, children: [run(V.title || '', { size: 22 })] }),
  new Paragraph({ alignment: AlignmentType.CENTER, spacing: { after: 40 },
    children: [run([C.location, C.phone, C.email].filter(Boolean).join('  |  '), { size: 19 })] }),
];
if (has(C.links)) children.push(new Paragraph({ alignment: AlignmentType.CENTER, spacing: { after: 60 }, children: [run(C.links.join('  |  '), { size: 19 })] }));

if (V.summary) children.push(section('Summary'), new Paragraph({ spacing: { after: 40 }, children: [run(V.summary)] }));
if (has(V.skills)) {
  children.push(section('Skills'));
  V.skills.forEach((s) => children.push(new Paragraph({ spacing: { after: 30 },
    children: [run(`${s.label}: `, { bold: true }), run((s.items || []).join(', '))] })));
}
if (has(V.roles)) {
  children.push(section('Experience'));
  V.roles.forEach((r) => {
    children.push(
      new Paragraph({ spacing: { before: 120, after: 0 }, keepNext: true, tabStops: [{ type: TabStopType.RIGHT, position: RIGHT_TAB }],
        children: [run(r.title || '', { bold: true }), run(`\t${r.dates || ''}`, { bold: true })] }),
      new Paragraph({ spacing: { after: 40 }, keepNext: true,
        children: [run([r.company, r.location].filter(Boolean).join(', '), { italics: true })] }),
      ...(r.bullets || []).map(bullet));
  });
}
if (has(V.projects)) {
  children.push(section('Projects'));
  V.projects.forEach((p) => {
    children.push(new Paragraph({ spacing: { before: 80, after: 30 }, keepNext: true,
      children: [run(p.name || '', { bold: true }), ...(p.note ? [run(`  (${p.note})`, { italics: true })] : [])] }),
      ...(p.bullets || []).map(bullet));
  });
}
if (has(V.certifications)) { children.push(section('Certifications')); V.certifications.forEach((c) => children.push(line(c))); }
if (has(V.education)) { children.push(section('Education')); V.education.forEach((e) => children.push(line(e))); }

const doc = new Document({
  creator: C.name || '', title: `${C.name || ''} - ${V.title || ''}`,
  styles: { default: { document: { run: { font: FONT, size: BODY } } } },
  numbering: { config: [{ reference: 'bullets', levels: [{ level: 0, format: LevelFormat.BULLET, text: '•',
    alignment: AlignmentType.LEFT, style: { paragraph: { indent: { left: 360, hanging: 240 } } } }] }] },
  sections: [{ properties: { page: { size: PAGE, margin: { top: MARGIN, bottom: MARGIN, left: MARGIN, right: MARGIN } } }, children }],
});
Packer.toBuffer(doc).then((buf) => fs.writeFileSync(out, buf));
