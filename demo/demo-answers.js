// The demo's answer bank (a prototype of #105): reads and writes the toolkit's own answer files on the pretend
// disk (demo-files.js), so the Answers page and Prepare share one source of truth. An answer edited on the
// page is the answer Prepare uses next time.
//
// Files (the same layout as the real home folder, see examples/user/reference/answers/README.md):
//   reference/answers/<topic>.md            shared answers, one "## label" entry each, "Key: value" lines then text
//   reference/answers/profiles/<name>.md    answers that replace the shared ones for one profile (same entry format)
//   reference/answers/open-questions.md     a table of questions still waiting for an answer (the queue)
//   base/Resume_Base.txt, base/CoverLetter_Base.txt, reference/confirmed-skills.md, reference/applicant-profile.toml
//
// Entries are rewritten one at a time: every other byte of a file stays as it was.
(function () {
  "use strict";
  var demo = window.JOBWATCH_DEMO = window.JOBWATCH_DEMO || {};
  var DIR = "reference/answers/", PROFILES_DIR = DIR + "profiles/";
  var QUEUE_FILE = DIR + "open-questions.md";
  var NOT_ANSWERS = {"README.md": 1, "open-questions.md": 1, "question-catalog.md": 1};
  var FIELD = /^([A-Z][A-Za-z ]{1,20}):[ \t]*(.*)$/;
  var disk = function () { return demo.files; };
  var baseName = function (p) { return p.split("/").pop(); };

  // ---- the entry format
  function parseBank(text) {
    var pre = [], entries = [], cur = null;
    text.split("\n").forEach(function (line) {
      if (/^## /.test(line)) { cur = {title: line.slice(3).trim(), lines: []}; entries.push(cur); }
      else if (cur) cur.lines.push(line);
      else pre.push(line);
    });
    entries.forEach(function (e) {
      var i = 0, m;
      e.fields = [];
      while (i < e.lines.length && (m = FIELD.exec(e.lines[i]))) { e.fields.push([m[1], m[2]]); i++; }
      e.body = e.lines.slice(i).join("\n").trim();
      e.raw = "## " + e.title + "\n" + e.lines.join("\n");
      e.dirty = false;
      delete e.lines;
    });
    return {pre: pre, entries: entries};
  }
  function buildEntry(e) {
    return "## " + e.title + "\n" + e.fields.map(function (f) { return f[0] + ": " + f[1]; }).join("\n") + (e.body ? "\n\n" + e.body : "") + "\n";
  }
  function renderBank(bank) {
    var parts = bank.pre.length ? [bank.pre.join("\n")] : [];
    bank.entries.forEach(function (e) { parts.push(e.dirty ? buildEntry(e) : e.raw); });
    return parts.join("\n");
  }
  var fieldIndex = function (e, key) { for (var i = 0; i < e.fields.length; i++) if (e.fields[i][0] === key) return i; return -1; };
  var getField = function (e, key) { var i = fieldIndex(e, key); return i < 0 ? "" : e.fields[i][1]; };
  function setField(e, key, value) {
    var i = fieldIndex(e, key);
    if (i >= 0) e.fields[i][1] = value; else e.fields.push([key, value]);
    e.dirty = true;
  }
  function dropField(e, key) { var i = fieldIndex(e, key); if (i >= 0) e.fields.splice(i, 1); }
  // The answer is the Answer: line, the Rule: line (pay), or the text under the fields (essays).
  function answerOf(e) {
    if (fieldIndex(e, "Answer") >= 0) return e.body ? getField(e, "Answer") + "\n" + e.body : getField(e, "Answer");
    if (fieldIndex(e, "Rule") >= 0) return getField(e, "Rule");
    return e.body;
  }
  function setAnswer(e, text) {
    text = String(text).replace(/\s+$/, "");
    if (fieldIndex(e, "Rule") >= 0 && fieldIndex(e, "Answer") < 0) { setField(e, "Rule", text.replace(/\s*\n+\s*/g, " ")); return; }
    if (fieldIndex(e, "Answer") >= 0 && text.indexOf("\n") < 0) { setField(e, "Answer", text); e.body = ""; e.dirty = true; return; }
    dropField(e, "Answer");
    e.body = text;
    e.dirty = true;
  }
  function seenAs(e) {
    return getField(e, "Seen as").split(/\s+\/\s+/).map(function (s) { return s.replace(/^"|"$/g, "").trim(); }).filter(Boolean);
  }
  var cloneEntry = function (e) { return {title: e.title, fields: e.fields.map(function (f) { return f.slice(); }), body: e.body, dirty: true}; };

  // ---- the bank: shared answers, with a profile's own replacing them
  function readBank(path) { var t = disk().read(path); return t == null ? null : parseBank(t); }
  function writeBank(path, bank) { disk().write(path, renderBank(bank)); }
  var profileFile = function (profile) { return PROFILES_DIR + profile + ".md"; };
  function answerFiles() {
    return disk().list(DIR).filter(function (p) { return p.indexOf(PROFILES_DIR) !== 0 && /\.md$/.test(p) && !NOT_ANSWERS[baseName(p)]; });
  }
  // [{file, title, entry, bank, source: "shared" | "profile", overrides: <the shared item it replaces>}]
  function load(profile) {
    var items = [];
    answerFiles().forEach(function (file) {
      var bank = readBank(file);
      bank.entries.forEach(function (entry) { items.push({file: file, title: entry.title, entry: entry, bank: bank, source: "shared", overrides: null}); });
    });
    if (profile && profile !== "shared") {
      var pf = profileFile(profile), pbank = readBank(pf);
      if (pbank) pbank.entries.forEach(function (entry) {
        var item = {file: pf, title: entry.title, entry: entry, bank: pbank, source: "profile", overrides: null};
        for (var i = 0; i < items.length; i++) if (items[i].title === entry.title && items[i].source === "shared") { item.overrides = items[i]; items[i] = item; return; }
        items.push(item);
      });
    }
    return items;
  }
  function save(profile, item, change) {
    var entry, bank, file;
    if (profile === "shared" || item.source === "profile") { entry = item.entry; bank = item.bank; file = item.file; }
    else {  // a shared answer edited for one profile: that profile gets its own copy
      file = profileFile(profile);
      bank = readBank(file) || parseBank("# Answers for the " + profile + " profile\n\nThese replace the shared answers when a job comes from this profile.\n");
      entry = cloneEntry(item.entry);
      bank.entries.push(entry);
    }
    if (change.answer != null) setAnswer(entry, change.answer);
    if (change.status) { setField(entry, "Status", change.status); }
    entry.dirty = true;
    writeBank(file, bank);
    return file;
  }
  function resetOverride(profile, item) {
    var bank = readBank(profileFile(profile));
    if (!bank) return;
    bank.entries = bank.entries.filter(function (e) { return e.title !== item.title; });
    writeBank(profileFile(profile), bank);
  }
  function addEntry(file, spec) {
    var bank = readBank(file) || parseBank("# " + baseName(file).replace(/\.md$/, "") + "\n");
    var e = {title: spec.title, fields: [["Status", spec.status || "draft"]], body: "", dirty: true};
    if (spec.seen) e.fields.push(["Seen as", spec.seen]);
    bank.entries.push(e);
    var answer = String(spec.answer || "").replace(/\s+$/, "");
    // a short answer is an Answer: line, as in facts.md; a longer one is the text under the fields, as in the essay files
    if (answer && answer.indexOf("\n") < 0 && answer.length <= 160) e.fields.push(["Answer", answer]);
    else e.body = answer;
    writeBank(file, bank);
  }

  // ---- the queue: questions that still need an answer once (open-questions.md)
  function queue() {
    var text = disk().read(QUEUE_FILE) || "", rows = [];
    text.split("\n").forEach(function (line) {
      if (!/^\|/.test(line) || /^\|[\s|:-]+\|?\s*$/.test(line)) return;
      var c = line.replace(/^\||\|\s*$/g, "").split("|").map(function (s) { return s.trim(); });
      if (c[0] === "Question type") return;
      rows.push({type: c[0], wording: c[1] || "", needs: c[2] || "", line: line});
    });
    return rows;
  }
  function removeQueued(row) {
    var text = disk().read(QUEUE_FILE) || "";
    disk().write(QUEUE_FILE, text.split("\n").filter(function (l) { return l !== row.line; }).join("\n"));
  }
  function answerQueued(row, spec) {
    var file = spec.profile && spec.profile !== "shared" && spec.dest === "profile" ? profileFile(spec.profile) : DIR + "facts.md";
    addEntry(file, {title: row.type, seen: row.wording, status: "approved", answer: spec.answer});
    removeQueued(row);
    return file;
  }

  // ---- the base documents
  var BASE = {resume: "base/Resume_Base.txt", letter: "base/CoverLetter_Base.txt", skills: "reference/confirmed-skills.md", profile: "reference/applicant-profile.toml"};
  function docs() {
    return {resume: disk().read(BASE.resume), letter: disk().read(BASE.letter), skills: disk().read(BASE.skills), profile: disk().read(BASE.profile)};
  }
  var DATE_LINE = /^[A-Z]+ \d{4}\s*-\s*(?:[A-Z]+ \d{4}|CURRENT|PRESENT)$/;
  // the toolkit's plain-text resume: "Name | Title", contact, then SUMMARY / EXPERIENCE / SKILLS / EDUCATION
  function parseResume(text) {
    var lines = String(text || "").split("\n").map(function (l) { return l.replace(/\s+$/, ""); });
    var head = (lines[0] || "").split("|"), out = {name: head[0].trim(), role: (head[1] || "").trim(), contact: lines[1] || "", summary: "", roles: [], skills: [], education: []};
    var section = "", summary = [];
    lines.slice(2).forEach(function (l) {
      if (/^(SUMMARY|EXPERIENCE|SKILLS|EDUCATION)$/.test(l.trim())) { section = l.trim(); return; }
      if (!l.trim()) return;
      if (section === "SUMMARY") summary.push(l.trim());
      else if (section === "EXPERIENCE") {
        if (l.indexOf("➢") === 0) { if (out.roles.length) out.roles[out.roles.length - 1].bullets.push(l.slice(1).trim()); }
        else if (DATE_LINE.test(l.trim()) && out.roles.length) out.roles[out.roles.length - 1].dates = l.trim();
        else out.roles.push({head: l.trim(), dates: "", bullets: []});
      } else if (section === "SKILLS") {
        var m = /^➢\s*([^:]+):\s*(.*)$/.exec(l);
        if (m) out.skills.push({category: m[1].trim(), items: m[2].split("|").map(function (s) { return s.trim(); }).filter(Boolean)});
      } else if (section === "EDUCATION") out.education.push(l.trim());
    });
    out.summary = summary.join(" ");
    return out;
  }
  // everything about the user in one readable file (the "skills and information" download)
  function skillsAndInfo(profile) {
    var d = docs(), r = parseResume(d.resume), out = ["# Skills and information", "", "Exported from the answer bank and base files. Edit the originals; this is a copy.", ""];
    if (r.name) out.push("## " + r.name, "", [r.role, r.contact].filter(Boolean).join(" · "), "");
    out.push("## Skills on the base resume");
    r.skills.forEach(function (s) { out.push("- **" + s.category + ":** " + s.items.join(", ")); });
    out.push("", "## Skills confirmed beyond the resume", "", (d.skills || "").split("\n").filter(function (l) { return /^\|/.test(l); }).join("\n") || "_None yet._", "", "## Answers");
    load(profile).forEach(function (it) {
      var a = answerOf(it.entry);
      out.push("", "### " + it.title + (it.source === "profile" ? " (" + profile + " profile)" : ""), a ? a : "_No answer written yet._");
    });
    out.push("", "## Application facts", "", "```toml", (d.profile || "").trim(), "```", "");
    return out.join("\n");
  }
  function everything(profile) {
    var d = docs();
    var bar = function (name) { return "\n\n==================== " + name + " ====================\n\n"; };
    return "Base resume, cover letter, skills and answers, exported together." + bar("Resume_Base.txt") + (d.resume || "") + bar("CoverLetter_Base.txt") + (d.letter || "") + bar("skills-and-information.md") + skillsAndInfo(profile);
  }

  // ---- the import prototype: read a pasted resume, propose what to add. (The real one is an agent skill, #105.)
  var AMBIGUOUS = {"Go": 1, "Make": 1, "Render": 1, "Linear": 1, "Square": 1, "Spring": 1, "Echo": 1, "Rocket": 1, "Fiber": 1, "Rails": 1, "Hive": 1, "Lit": 1, "Solid": 1, "Remix": 1, "Bun": 1, "Chef": 1, "Puppet": 1, "Swift": 1, "Ruby": 1, "Dart": 1, "Elm": 1, "Nim": 1, "Crystal": 1, "Raku": 1, "Hack": 1, "D": 1, "R": 1, "V": 1, "C": 1, "Testing": 1, "Security": 1, "Mobile": 1, "Backend": 1, "Analytics": 1, "Leadership": 1, "Communication": 1, "Documentation": 1, "Debugging": 1, "Architecture": 1, "Storage": 1, "Networking": 1, "Monitoring": 1, "Logging": 1, "Streaming": 1, "Compliance": 1, "Audit": 1, "Retail": 1, "Media": 1, "Government": 1, "Energy": 1};
  function extractSkills(text) {
    var catalog = (window.RTK_TERMS && window.RTK_TERMS.tech) || [], found = [], ambiguous = [], seen = {};
    catalog.forEach(function (pair) {
      var name = pair[0], key = name.toLowerCase();
      if (seen[key]) return;
      var rx = new RegExp("(?<![\\w.#+])" + name.replace(/[.*+?^${}()|[\]\\#]/g, "\\$&").replace(/\s+/g, "\\s+") + "(?![\\w#+])");
      var at = text.search(rx);
      if (at < 0) return;
      seen[key] = 1;
      (AMBIGUOUS[name] ? ambiguous : found).push({name: name, at: at, category: pair[1]});
    });
    found.sort(function (a, b) { return a.at - b.at; });
    return {found: found, ambiguous: ambiguous};
  }
  var today = function () { var d = new Date(); return d.getFullYear() + "-" + ("0" + (d.getMonth() + 1)).slice(-2) + "-" + ("0" + d.getDate()).slice(-2); };
  function addConfirmedSkills(names, source) {
    var text = disk().read(BASE.skills) || "# Confirmed skills and experience beyond the base resume\n\n| Skill | Source | Notes |\n|---|---|---|\n";
    var have = {};
    text.split("\n").forEach(function (l) { var m = /^\|\s*([^|]+?)\s*\|/.exec(l); if (m) have[m[1].toLowerCase()] = 1; });
    var fresh = names.filter(function (n) { return !have[n.toLowerCase()]; });
    if (!fresh.length) return 0;
    var lines = text.replace(/\n+$/, "").split("\n");
    fresh.forEach(function (n) { lines.push("| " + n + " | " + source + " | |"); });
    disk().write(BASE.skills, lines.join("\n") + "\n");
    return fresh.length;
  }
  function replaceBaseResume(text) {
    var old = disk().read(BASE.resume);
    if (old) disk().write(BASE.resume + ".bak-" + today().replace(/-/g, ""), old);  // a dated copy first, as for any file
    disk().write(BASE.resume, text.replace(/\s+$/, "") + "\n");
  }

  // descriptions of the answer files, from the answer bank's own README table
  function fileNotes() {
    var notes = {}, readme = disk().read(DIR + "README.md") || "";
    readme.split("\n").forEach(function (l) {
      var m = /^\|\s*`([^`]+\.md)`\s*\|\s*(.+?)\s*\|\s*$/.exec(l);
      if (m) notes[m[1]] = m[2];
    });
    return notes;
  }

  demo.answers = {
    DIR: DIR, QUEUE_FILE: QUEUE_FILE, BASE: BASE,
    parseBank: parseBank, renderBank: renderBank, getField: getField, setField: setField, answerOf: answerOf, setAnswer: setAnswer, seenAs: seenAs,
    load: load, save: save, resetOverride: resetOverride, addEntry: addEntry, answerFiles: answerFiles, profileFile: profileFile, fileNotes: fileNotes,
    queue: queue, removeQueued: removeQueued, answerQueued: answerQueued,
    docs: docs, parseResume: parseResume, skillsAndInfo: skillsAndInfo, everything: everything,
    extractSkills: extractSkills, addConfirmedSkills: addConfirmedSkills, replaceBaseResume: replaceBaseResume
  };
})();
