// The demo's stand-in for toolkit-server on the document editor (the server's own editor.html, copied by
// scripts/build_demo.py). Documents are the sample user's; saves stay in this browser; the preview, checks and
// lengths are a simplified version worked out here. No request is made.
(function () {
  "use strict";
  var KEY = "jobwatch.demo.docs", vfs = window.DEMO_VFS || {};
  var base = vfs["base/Resume_Base.txt"] || "";
  var seed = {
    "base/CoverLetter_Base.txt": vfs["base/CoverLetter_Base.txt"] || "",
    "base/Resume_Base.txt": base,
    "tailored/Initech/Resume_Initech.txt": base
  };
  var saved = function () { try { return JSON.parse(localStorage.getItem(KEY)) || {}; } catch (e) { return {}; } };
  var docs = function () { return Object.assign({}, seed, saved()); };
  var keep = function (path, text) {
    var all = saved();
    all[path] = text;
    try { localStorage.setItem(KEY, JSON.stringify(all)); } catch (e) { /* storage blocked: kept until reload */ seed[path] = text; }
  };
  var MARKS = "jobwatch.demo.sent";
  var marks = function () { try { return JSON.parse(localStorage.getItem(MARKS)) || {}; } catch (e) { return {}; } };
  var sendable = {"tailored/Initech/Resume_Initech.txt": true};  // nothing is rendered here, but marking can be tried
  // a made-up posting for the made-up tailored resume
  var POSTING = {id: "initech-demo.md", title: "Software Engineer",
    text: "Software Engineer at Initech. You will build React and TypeScript screens backed by Node.js services on AWS, " +
      "with PostgreSQL, Docker and Kubernetes. GraphQL and Terraform help."};
  var NAMES = ["AWS", "Docker", "GraphQL", "Kubernetes", "Node.js", "PostgreSQL", "React", "Terraform", "TypeScript", "Python"];
  var escaped = function (s) { return s.replace(/[.*+?^${}()|[\]\\]/g, "\\$&"); };
  var names = function (name, text) { return new RegExp("(^|[^A-Za-z0-9])" + escaped(name) + "(?![A-Za-z0-9])", "i").test(text); };
  function coverage(path, text) {
    if (path.indexOf("tailored/Initech/") !== 0) {
      return {postings: [], posting: "", mentioned: [], missing: [], note: "The demo has one made-up posting, for Initech."};
    }
    var asked = NAMES.filter(function (n) { return names(n, POSTING.text); });
    return {postings: [{id: POSTING.id, title: POSTING.title}], posting: POSTING.id, note: "",
      mentioned: asked.filter(function (n) { return names(n, text); }), missing: asked.filter(function (n) { return !names(n, text); })};
  }
  var describe = function (path) {
    var parts = path.split("/"), tailored = parts[0] === "tailored" && parts.length > 2;
    return {path: path, made: [], company: tailored ? parts[1] : "Base documents", type: /cover/i.test(path) ? "Cover letter" : "Resume",
      variant: /_copy/.test(path) ? "copy" : ""};
  };

  // ---- resume profiles and the preview: demo-preview.js
  var P = window.DEMO_PREVIEW, BOOK = P.book;
  var store = P.store, profiles = P.profiles, byId = P.byId, put = P.save;
  var kindOf = function (path) { return /cover/i.test(path) ? "letter" : "resume"; };
  function preview(path, text, changes, id) {
    var p = byId(id !== undefined ? id : store().use[path]) || {rules: {}, design: {}};
    return P.render(path, text, Object.assign({}, p.rules, changes && changes.rules), Object.assign({}, p.design, changes && changes.design));
  }

  var reply = function (status, value) {
    return Promise.resolve({ok: status < 300, status: status, json: function () { return Promise.resolve(value); }});
  };
  function api(method, url, body) {
    var u = new URL(url, "http://demo.invalid"), path = u.searchParams.get("path") || "";
    if (u.pathname === "/api/documents") return reply(200, Object.keys(docs()).sort().map(describe));
    if (u.pathname === "/api/preview") { var asked = JSON.parse(body); return reply(200, preview(asked.path, asked.text, asked.changes, asked.rules)); }
    if (u.pathname === "/api/rules") {
      var kind = kindOf(path);
      return reply(200, {kind: kind, assigned: store().use[path] || "", fields: BOOK.fields[kind], problems: [],
        layouts: (BOOK.layouts || {})[kind] || [],
        profiles: profiles().filter(function (p) { return p.doc_type === kind; })});
    }
    if (u.pathname === "/api/rules/use") {
      var s = store();
      s.use[path] = u.searchParams.get("id") || "";
      put(s);
      return reply(200, {ok: true});
    }
    if (u.pathname === "/api/rules/save") {
      var made = JSON.parse(body), st = store(), base = byId(made.base);
      var id = "mine/" + made.name.toLowerCase().replace(/[^a-z0-9]+/g, "-").replace(/^-|-$/g, "");
      var old = byId(id);
      if (old && !made.overwrite) return reply(400, {error: "You already have rules called " + made.name});
      var mine = {id: id, name: made.name, doc_type: made.kind, description: "Your rules", editable: true, source_label: "Yours (this browser)",
        extends: old ? old.extends : made.base,
        rules: Object.assign({}, (old || base || {}).rules, made.rules), design: Object.assign({}, (old || base || {}).design, made.design)};
      st.mine = st.mine.filter(function (p) { return p.id !== id; }).concat([mine]);
      put(st);
      return reply(200, {id: id});
    }
    if (u.pathname === "/api/document" && method === "GET") {
      return reply(200, {path: path, text: docs()[path] || "", pdf: false, docx: false, sendable: !!sendable[path], marked: marks()[path] || ""});
    }
    if (u.pathname === "/api/coverage") { var about = JSON.parse(body); return reply(200, coverage(about.path, about.text)); }
    if (u.pathname === "/api/sent") {
      var all = marks();
      if (u.searchParams.get("mark") === "1") all[path] = new Date().toISOString().slice(0, 10); else delete all[path];
      try { localStorage.setItem(MARKS, JSON.stringify(all)); } catch (e) { /* storage blocked: the mark is lost on reload */ }
      return reply(200, {marked: all[path] || ""});
    }
    if (u.pathname === "/api/document") {
      if (u.searchParams.get("new") === "1" && (docs()[path] != null || !/^(base|tailored)\/[^.]+\.txt$/.test(path))) {
        return reply(400, {error: "Pick a new name under tailored/ or base/ that ends in .txt"});
      }
      if (marks()[path]) return reply(400, {error: "Marked as sent: use Save as a copy"});
      keep(path, String(body));
      return reply(200, {ok: true});
    }
    return reply(404, {error: "not part of the demo"});
  }
  // Rendering needs the toolkit on your machine: say so where the real editor shows the command's progress.
  function runner() {
    var box = document.createElement("p");
    box.setAttribute("role", "status");
    return {box: box, start: function () {
      box.textContent = "Demo: the toolkit on your machine renders the PDF here. Nothing was rendered.";
    }};
  }
  window.RTK_SERVER = {api: api, ui: {runner: runner}};

  var note = document.createElement("p");
  note.className = "t-muted";
  note.textContent = "Demo: a made-up user. Saves stay in this browser. The page uses the toolkit's own format; what the rules change " +
    "in the text is an estimate, marked in yellow.";
  var header = document.querySelector("main");
  if (header) header.prepend(note);
})();
