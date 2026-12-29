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
  var describe = function (path) {
    var parts = path.split("/"), tailored = parts[0] === "tailored" && parts.length > 2;
    return {path: path, made: [], company: tailored ? parts[1] : "Base documents", type: /cover/i.test(path) ? "Cover letter" : "Resume",
      variant: /_copy/.test(path) ? "copy" : ""};
  };

  var esc = function (s) { return s.replace(/&/g, "&amp;").replace(/</g, "&lt;").replace(/>/g, "&gt;"); };
  var BUDGET = {SUMMARY: 550, SKILLS: 113, total: 3650}, ROLE_BUDGET = [220, 200, 170];
  var FILLER = /\b(significantly|sophisticated|rigorously|seamlessly|elegant|comprehensive|mission-critical|cutting-edge|robust|diverse|numerous|essential)\b/i;
  function preview(path, text) {
    var letter = /cover/i.test(path), section = "", role = -1, summary = "", openers = {}, lengths = [], issues = [], html = [];
    var lines = text.split("\n");
    var check = function (where, n, limit) {
      lengths.push([where, n, limit]);
      if (n > limit) issues.push({level: "error", where: where, message: n + " characters; the limit is " + limit});
    };
    lines.forEach(function (raw, i) {
      var line = raw.trim();
      if (!line) { openers = section === "EXPERIENCE" ? openers : {}; return; }
      var filler = FILLER.exec(line);
      if (filler) issues.push({level: "warn", where: "line " + (i + 1), message: "filler word \"" + filler[1] + "\""});
      if (letter) { html.push("<p>" + esc(line) + "</p>"); return; }
      if (/^(SUMMARY|EXPERIENCE|SKILLS|EDUCATION)$/.test(line)) { section = line; html.push("<h2>" + line + "</h2>"); return; }
      if (!section) { html.push(html.length ? "<p class=c>" + esc(line) + "</p>" : "<h1>" + esc(line) + "</h1>"); return; }
      var bullet = /^[➢*•-]\s*/.test(line);
      if (section === "SUMMARY") summary += (summary ? " " : "") + line;
      if (section === "EXPERIENCE" && /\|/.test(line) && !bullet) { role++; openers = {}; html.push("<h3>" + esc(line) + "</h3>"); return; }
      if (section === "EXPERIENCE" && bullet) {
        var body = line.replace(/^[➢*•-]\s*/, ""), verb = body.split(" ")[0].toLowerCase();
        check("role " + (role + 1) + ": " + body.slice(0, 24) + "…", body.length, ROLE_BUDGET[Math.min(Math.max(role, 0), 2)]);
        if (openers[verb]) issues.push({level: "warn", where: "line " + (i + 1), message: "two bullets start with \"" + verb + "\""});
        openers[verb] = true;
      }
      if (section === "SKILLS") check("skills: " + line.replace(/^➢\s*/, "").split(":")[0], line.length, BUDGET.SKILLS);
      html.push("<p" + (bullet ? " class=b" : "") + ">" + esc(line) + "</p>");
    });
    if (!letter) {
      check("summary", summary.length, BUDGET.SUMMARY);
      check("whole resume", text.trim().length, BUDGET.total);
    }
    var css = "body{font:11px/1.45 Avenir Next,Helvetica,Arial,sans-serif;color:#111;margin:28px 34px;border-top:4px solid #1a5fb4;padding-top:14px}" +
      "h1{font-size:19px;margin:0}h2{font-size:12px;color:#1a5fb4;margin:12px 0 4px;letter-spacing:.06em}h3{font-size:11px;margin:7px 0 2px}" +
      "p{margin:2px 0}.c{color:#444}.b{padding-left:14px;text-indent:-14px}";
    return {kind: letter ? "letter" : "resume", html: "<!doctype html><style>" + css + "</style>" + html.join(""), lengths: lengths, issues: issues};
  }

  var reply = function (status, value) {
    return Promise.resolve({ok: status < 300, status: status, json: function () { return Promise.resolve(value); }});
  };
  function api(method, url, body) {
    var u = new URL(url, "http://demo.invalid"), path = u.searchParams.get("path") || "";
    if (u.pathname === "/api/documents") return reply(200, Object.keys(docs()).sort().map(describe));
    if (u.pathname === "/api/preview") { var asked = JSON.parse(body); return reply(200, preview(asked.path, asked.text)); }
    if (u.pathname === "/api/document" && method === "GET") return reply(200, {path: path, text: docs()[path] || "", pdf: false});
    if (u.pathname === "/api/document") {
      if (u.searchParams.get("new") === "1" && (docs()[path] != null || !/^(base|tailored)\/[^.]+\.txt$/.test(path))) {
        return reply(400, {error: "Pick a new name under tailored/ or base/ that ends in .txt"});
      }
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
  var ask = function () { return Promise.resolve(false); };  // nothing in the demo was ever sent
  window.RTK_SERVER = {api: api, ui: {runner: runner, ask: ask}};

  var note = document.createElement("p");
  note.className = "t-muted";
  note.textContent = "Demo: a made-up user. Saves stay in this browser, and the preview and checks are simplified; " +
    "the real editor shows your own resume format.";
  var header = document.querySelector("main");
  if (header) header.prepend(note);
})();
