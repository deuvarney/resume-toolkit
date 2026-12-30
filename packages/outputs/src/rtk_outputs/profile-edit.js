// Changing your profile from the results page (#165). The pencil turns on edit mode: a skill, a title's words or
// a card's location can be changed there. Warnings, "less preferred" notes and the rejected and outside-the-US
// rows have their own "Change…" buttons, and an open description offers the technologies it names. Changes go into
// toolkit.toml (and home states into the applicant profile) with the Profiles page's writer (toml.js): backup,
// changelog line, undo; nothing connected = the lines to paste. It never adds anything to a resume.
(function () {
  "use strict";
  var T = window.RTKTOML, main = document.getElementById("main"), toggle = document.getElementById("editprof");
  if (!T || !main || !toggle) return;
  var on = false;
  var SKILLS = ".card.job .chips.skills span.chip";
  var APPLICANT = "reference/applicant-profile.toml";

  var style = document.createElement("style");
  style.textContent = "#editprof[aria-pressed=true]{background:var(--accent);color:#fff;border-color:var(--accent)}" +
    "body.editing " + SKILLS + ",body.editing .chips.facts .chip.loc-edit{cursor:pointer;outline:1px dashed var(--accent);outline-offset:1px}" +
    ".titlewords{margin-left:8px;vertical-align:middle;height:22px;font-size:12px}body:not(.editing) .titlewords{display:none}" +
    ".fixrow{display:flex;flex-wrap:wrap;gap:6px;margin:2px 0 6px}body:not(.editing) .fixrow,body:not(.editing) .fix{display:none}" +
    "mark.hl,.hl-legend .hl{color:inherit;background:none;border-radius:4px;padding:0 3px}" +
    ".hl-legend{display:flex;flex-wrap:wrap;gap:var(--s2);margin-bottom:var(--s3);font-size:var(--fs-small)}" +
    ".hl.hl-have{background:color-mix(in srgb,#2e9e5b 24%,transparent)}.hl.hl-breaker{background:color-mix(in srgb,#d64545 26%,transparent)}" +
    ".hl.hl-less{background:color-mix(in srgb,#d98a1f 28%,transparent)}.hl.hl-flag{background:color-mix(in srgb,#c9b400 28%,transparent)}" +
    ".hl.hl-place{background:color-mix(in srgb,#3b7ddd 22%,transparent)}" +
    "body.editing .hl.hl-known{border-bottom:2px dotted var(--accent)}body.editing mark.hl{cursor:pointer}" +
    "body:not(.editing) .hl-legend .hl-known,body:not(.editing) .desc-tools{display:none}" +
    ".desc-tools{display:flex;flex-wrap:wrap;align-items:center;gap:var(--s3);margin-top:var(--s4,20px);padding-top:var(--s3);border-top:1px solid var(--line)}" +
    "#editdlg .dlg-head{gap:var(--s2);justify-content:flex-start}#editdlg .dlg-head .x{margin-left:auto}" +
    "#editdlg .kind{font-size:12px;font-weight:700;letter-spacing:.05em;text-transform:uppercase;border-radius:999px;padding:3px 10px;color:var(--ink)}" +
    "#editdlg .kind-skill{background:color-mix(in srgb,#2e9e5b 28%,transparent)}#editdlg .kind-title{background:color-mix(in srgb,#8b5cf6 28%,transparent)}" +
    "#editdlg .kind-place{background:color-mix(in srgb,#3b7ddd 28%,transparent)}#editdlg .kind-setting{background:color-mix(in srgb,#d98a1f 30%,transparent)}" +
    "#editdlg .kind-text{background:var(--raise)}" +
    "#editdlg .choices{display:grid;gap:var(--s2);margin:var(--s3) 0}#editdlg .choices button{display:block;height:auto;min-width:0;padding:var(--s2) var(--s3);line-height:1.4;"
      + "white-space:normal;text-align:left}" +
    "#editdlg button[aria-pressed=true]{outline:2px solid var(--accent);font-weight:700}" +
    "#editdlg fieldset{border:1px solid var(--line);border-radius:var(--r);margin:var(--s3) 0;padding:var(--s2) var(--s3)}" +
    "#editdlg fieldset label{display:inline-flex;gap:4px;align-items:center;margin-right:var(--s3)}" +
    "#editdlg .word{display:flex;flex-wrap:wrap;gap:var(--s2);align-items:center;justify-content:space-between;padding:4px 0;border-bottom:1px solid var(--line)}" +
    "#editdlg .line{display:flex;flex-wrap:wrap;gap:var(--s2);align-items:center;margin:var(--s2) 0}#editdlg [hidden]{display:none}" +
    "#editdlg input[type=text],#editdlg input[type=number]{min-width:0;max-width:16em}" +
    "#editdlg pre{overflow:auto;padding:var(--s2);background:var(--raise);border-radius:var(--r);font-size:var(--fs-small)}";
  document.head.append(style);

  function el(tag, attrs, kids) {
    var n = document.createElement(tag);
    Object.keys(attrs || {}).forEach(function (k) { n.setAttribute(k, attrs[k]); });
    [].concat(kids == null ? [] : kids).forEach(function (c) { if (c != null) n.append(c); });
    return n;
  }
  function button(label, attrs, act) {
    var b = el("button", Object.assign({type: "button", "class": "btn sm"}, attrs || {}), label);
    b.addEventListener("click", function (e) { e.preventDefault(); e.stopPropagation(); act(b); });
    return b;
  }
  var lc = function (s) { return String(s).toLowerCase(); };
  var without = function (list, name) { return (list || []).filter(function (x) { return lc(x) !== lc(name); }); };
  var hasIn = function (list, name) { return without(list, name).length !== (list || []).length; };
  var escaped = function (s) { return String(s).replace(/[.*+?^${}()|[\]\\]/g, "\\$&"); };
  // the whole word, in any case; "+", "#" and "." stay part of a name (C#, C++, .NET)
  var pattern = function (name) { return "(?i)(?<![\\w+#])" + escaped(name) + "(?![\\w+#])"; };
  var fail = function (e) { window.toast(String((e && e.message) || e)); };
  // a chip's text, without its mark and the words for screen readers
  function textOf(node) {
    var copy = node.cloneNode(true);
    copy.querySelectorAll(".sr-only,[aria-hidden],button").forEach(function (x) { x.remove(); });
    return copy.textContent.trim();
  }
  var jobOf = function (node) {
    var host = node.closest("[data-id]");
    return host && typeof JOBS !== "undefined" ? JOBS.get(host.getAttribute("data-id")) : null;
  };

  // ---- what each card and row offers (they are redrawn often, so watch)
  function fixButton(label, act, about) {
    return button(label, {"class": "btn sm fix", "aria-label": label.replace("…", "") + " for " + about}, act);
  }
  function fixesFor(stacks, location) {
    return stacks.map(function (s) {
      if (s === "Location") return fixButton("Location rules…", function () { openLocation(location); }, "location");
      return fixButton("Change " + s + "…", function () { openSkill(s); }, s);
    });
  }
  function once(node, key) { if (node.hasAttribute(key)) return false; node.setAttribute(key, ""); return true; }
  function decorate() {
    main.querySelectorAll(".card.job").forEach(function (card) {
      var j = jobOf(card);
      if (!j) return;
      card.querySelectorAll(":scope > .note.warn").forEach(function (p, i) {
        var w = (j.warnings || [])[i];
        if (w && once(p, "data-fix")) p.after(el("div", {"class": "fixrow"}, fixesFor(w.stacks || [], j.location)));
      });
      card.querySelectorAll(":scope > .note.pref").forEach(function (p, i) {
        var reason = (j.less_preferred || [])[i] || "", name = reason.split(/ required:| in the title/)[0];
        if (name && name !== reason && once(p, "data-fix")) p.after(el("div", {"class": "fixrow"}, fixesFor([name], j.location)));
      });
      card.querySelectorAll(".chips.status .warnchip").forEach(function (chip) {
        var label = chip.textContent, kind = /required section/.test(label) ? "required" : /PERM/.test(label) ? "labor" : "";
        if (kind && once(chip, "data-fix"))
          chip.after(fixButton("Change…", function () { kind === "required" ? openRequired() : openLabor(); },
            kind === "required" ? "postings with no required section" : "green-card ads"));
      });
    });
    main.querySelectorAll("tr.job").forEach(function (tr) {
      var j = jobOf(tr), cell = tr.cells[1];
      if (!j || !cell || !once(tr, "data-fix")) return;
      var fixes = j.status === "non_us" ? [fixButton("Location rules…", function () { openLocation(j.location); }, j.title)]
        : fixesFor(j.blockers || [], j.location);
      fixes.push(fixButton("Title words…", function () { openTitle(j.title); }, j.title));
      cell.append(el("div", {"class": "fixrow"}, fixes));
    });
    main.querySelectorAll(".card.job .desc-body").forEach(highlight);
  }
  // the description: what your profile already says about is coloured where it is written; while editing, other
  // technologies are underlined and each can be clicked. Any selected text can be filed too.
  var SKIP = ["r", "d", "v", "c", "go", "express", "echo", "make", "room", "less", "hack", "gin", "fiber", "rocket", "solid", "lit", "ada", "render", "railway", "security", "testing", "documentation", "monitoring", "logging", "storage", "networking", "reliability", "backend", "apis", "analytics", "streaming", "mobile"];
  var KINDS = {have: "a skill you have", breaker: "a deal breaker", less: "less preferred", flag: "flagged", place: "a location", known: "not in your profile"};
  var marksConfig = null;  // read once, until a save changes it
  async function marksFor(j) {
    marksConfig = marksConfig || Promise.all([config(false), applicant(false)]);
    var got = await marksConfig, c = got[0], me = got[1], found = new Map();
    var add = function (name, kind) { if (name && !found.has(lc(name))) found.set(lc(name), {name: name, kind: kind}); };
    Object.keys(c.value("stack", "dealbreakers") || {}).forEach(function (n) { add(n, "breaker"); });
    Object.keys(c.value("stack", "less_preferred") || {}).forEach(function (n) { add(n, "less"); });
    (c.value("skills", "my_skills") || []).concat(c.value("skills", "common_skills") || [], j.my_skills || []).forEach(function (n) { add(n, "have"); });
    Object.keys(c.value("stack", "flags") || {}).forEach(function (n) { add(n, "flag"); });
    var location = (me && me.data.location) || {};
    [j.location].concat(j.locations || [], location.commute_area || []).forEach(function (p) {
      var name = typeof p === "string" ? p : p && p.name;
      if (name) { add(name, "place"); add(name.split(",")[0].trim(), "place"); }
    });
    ["remote", "hybrid", "on-site", "onsite", "relocation"].forEach(function (n) { add(n, "place"); });
    ((window.RTK_TERMS || {}).tech || []).forEach(function (t) {
      if (t[1] !== "Practice" && t[1] !== "Domain" && t[1] !== "Tool" && SKIP.indexOf(lc(t[0])) < 0) add(t[0], "known");
    });
    return found;
  }
  async function highlight(body) {
    if (!once(body, "data-fix")) return;
    var j = jobOf(body);
    if (!j) return;
    var found = await marksFor(j);
    var names = Array.from(found.keys()).filter(function (n) { return n.length > 1; }).sort(function (a, b) { return b.length - a.length; });
    var rx = new RegExp("(^|[^A-Za-z0-9_+#])(" + names.map(escaped).join("|") + ")(?![A-Za-z0-9_+#])", "gi");
    var walker = document.createTreeWalker(body, NodeFilter.SHOW_TEXT), nodes = [], used = new Set();
    while (walker.nextNode()) nodes.push(walker.currentNode);
    nodes.forEach(function (node) {
      var text = node.nodeValue, parts = [], last = 0, m;
      rx.lastIndex = 0;
      while ((m = rx.exec(text))) {
        var start = m.index + m[1].length, word = m[2], hit = found.get(lc(word));
        // short names (AWS, iOS) only as written: "Go" is not "go"
        if (word.length <= 3 && word !== hit.name) continue;
        parts.push(text.slice(last, start), el("mark", {"class": "hl hl-" + hit.kind, "data-term": word, title: word + ": " + KINDS[hit.kind]}, word));
        last = start + word.length;
        used.add(hit.kind);
      }
      if (parts.length) node.replaceWith.apply(node, parts.concat(text.slice(last)));
    });
    var legend = el("div", {"class": "hl-legend"}, Object.keys(KINDS).filter(function (k) { return used.has(k); }).map(function (k) {
      return el("span", {"class": "hl hl-" + k}, KINDS[k]);
    }));
    var pick = button("Use selected text…", {"class": "btn sm usesel"}, function () {
      var s = String(window.getSelection()).replace(/\s+/g, " ").trim();
      if (!s || s.length > 60) return window.toast("Select a word or short phrase in the description first.");
      openPicked(s, j);
    });
    pick.addEventListener("mousedown", function (e) { e.preventDefault(); });  // keep the selection
    body.prepend(legend);
    body.append(el("div", {"class": "desc-tools"}, [pick, el("span", {"class": "t-muted"}, "Select any words above, then say what they are.")]));
    clickable(body);
  }
  function clickable(root) {
    root.querySelectorAll("mark.hl").forEach(function (m) {
      if (on) { m.setAttribute("role", "button"); m.setAttribute("tabindex", "0"); }
      else { m.removeAttribute("role"); m.removeAttribute("tabindex"); }
    });
  }
  // after a change: colour again from the new settings
  function recolour() {
    marksConfig = null;
    main.querySelectorAll(".desc-body[data-fix]").forEach(function (body) {
      body.querySelectorAll(".hl-legend,.desc-tools").forEach(function (x) { x.remove(); });
      body.querySelectorAll("mark.hl").forEach(function (m) { m.replaceWith(m.textContent); });
      body.normalize();
      body.removeAttribute("data-fix");
      highlight(body);
    });
  }
  function openPicked(text, j) {
    var choice = function (label, about, key, act) {
      return button([el("strong", {}, label), " · " + about], {"class": "btn", "data-picked": key}, function () { dialog.close(); act(); });
    };
    show("text", "“" + text + "”", [el("p", {"class": "t-muted"}, "What is this? That decides which part of your profile it goes to."),
      el("div", {"class": "choices"}, [
        choice("A skill or technology", "You have it, won't work with it, or haven't used it.", "skill", function () { openSkill(text); }),
        choice("Words for a job title", "Titles you want, or want left out.", "title", function () { openTitle(text); }),
        choice("A place", "Where a job may be, or where you can work from.", "place", function () { openLocation(j.location && lc(j.location) === lc(text) ? j.location : text, text); })])]);
  }
  function mark() {
    main.querySelectorAll(SKILLS).forEach(function (c) {
      if (on) { c.setAttribute("role", "button"); c.setAttribute("tabindex", "0"); }
      else { c.removeAttribute("role"); c.removeAttribute("tabindex"); }
    });
    main.querySelectorAll(".card.job .chips.facts .chip").forEach(function (c) {
      var j = jobOf(c);
      if (!j || !j.location || (c.textContent !== j.location && !c.classList.contains("places"))) return;
      c.classList.add("loc-edit");
      if (on) { c.setAttribute("role", "button"); c.setAttribute("tabindex", "0"); }
      else { c.removeAttribute("role"); c.removeAttribute("tabindex"); }
    });
    decorate();
    clickable(main);
    if (!on) return;
    main.querySelectorAll(".card.job h3").forEach(function (h) {
      if (h.querySelector(".titlewords")) return;
      var title = textOf(h);
      h.append(button("Title words…", {"class": "btn sm titlewords", "aria-label": "Title words of " + title}, function () { openTitle(title); }));
    });
  }
  new MutationObserver(mark).observe(main, {childList: true, subtree: true});
  toggle.addEventListener("click", function () {
    on = !on;
    toggle.setAttribute("aria-pressed", String(on));
    document.body.classList.toggle("editing", on);
    mark();
    if (on) return window.toast("Edit profile: click a skill, a location, or a title's words.");
  });
  function act(e) {
    if (!on) return;
    var chip = e.target.closest(SKILLS), loc = e.target.closest(".chips.facts .chip.loc-edit"), hit = e.target.closest("mark.hl");
    if (!chip && !loc && !hit) return;
    if (hit && String(window.getSelection()).trim() && e.type === "click") return;  // selecting, not clicking
    if (e.type === "keydown" && e.key !== "Enter" && e.key !== " ") return;
    e.preventDefault();
    e.stopPropagation();
    if (chip) return openSkill(textOf(chip));
    if (hit) return hit.classList.contains("hl-place") ? openLocation(jobOf(hit).location) : openSkill(hit.getAttribute("data-term"));
    var j = jobOf(loc);
    openLocation(j.location);
  }
  main.addEventListener("click", act, true);
  main.addEventListener("keydown", act, true);
  mark();

  // ---- the config, through the results page's own connections (fileHandle, changeFile)
  var read = async function (file) { return (await file.getFile()).text(); };
  async function config(ask) {
    var loc = await fileHandle("config", {ask: ask !== false}), text = loc ? await read(loc.file) : "";
    try { await window.loadScript("data/settings.js?t=" + Date.now()); } catch (e) { /* older pages */ }
    var settings = (window.JOBWATCH || {}).settings || {plugins: {}};
    var data = loc ? T.tomlParse(text) : null;
    var profiles = (data && data.profiles) || {};
    var names = data ? Object.keys(profiles) : Object.keys(settings.profiles || {});
    var parentOf = function (n) { return (profiles[n] || (((settings.profiles || {})[n] || {}).own) || {}).extends; };
    var ownOf = function (n, plugin) { return (((profiles[n] || (((settings.profiles || {})[n] || {}).own) || {}).plugins) || {})[plugin] || {}; };
    // the value in force for a profile (null = every profile): its own or a parent's, else [plugins.*] as
    // written, else the plugin's default. Writing a list must not drop what it had.
    function value(plugin, key, profile) {
      for (var n = profile, i = 0; n && i < 20; n = parentOf(n), i++)
        if (ownOf(n, plugin)[key] !== undefined) return T.clone(ownOf(n, plugin)[key]);
      var written = (((data || {}).plugins || {})[plugin] || {})[key];
      if (written === undefined) written = (((settings.plugins || {})[plugin] || {}).base || {})[key];
      if (written === undefined) written = ((((settings.plugins || {})[plugin] || {}).schema || {})[key] || {}).default;
      return T.clone(written);
    }
    var overriding = function (plugin, key) { return names.filter(function (n) { return ownOf(n, plugin)[key] !== undefined; }); };
    return {loc: loc, text: text, data: data, value: value, names: names, overriding: overriding};
  }

  // ---- which profiles a change goes to: remembered while the page is open
  var scope = {all: true, names: new Set()};
  function scopeBox(c, changed) {
    if (!c.names.length) return null;
    var radio = function (value, label) {
      var i = el("input", {type: "radio", name: "editscope", value: value});
      i.checked = (value === "all") === scope.all;
      i.addEventListener("change", function () { scope.all = value === "all"; boxes.hidden = scope.all; if (changed) changed(); });
      return el("label", {}, [i, label]);
    };
    var boxes = el("div", {"class": "line"}, c.names.map(function (n) {
      var i = el("input", {type: "checkbox", value: n});
      i.checked = scope.names.has(n);
      i.addEventListener("change", function () { i.checked ? scope.names.add(n) : scope.names.delete(n); if (changed) changed(); });
      return el("label", {}, [i, n]);
    }));
    boxes.hidden = scope.all;
    return el("fieldset", {}, [el("legend", {}, "Save for"), radio("all", "Every profile"), radio("some", "Only these profiles"), boxes]);
  }
  // [null] = [plugins.*]; else the chosen profile names
  function targets(c) {
    if (scope.all) return [null];
    var chosen = c.names.filter(function (n) { return scope.names.has(n); });
    if (!chosen.length) window.toast("Tick at least one profile, or choose Every profile.");
    return chosen;
  }
  var pathOf = function (target, plugin) { return target ? ["profiles", target, "plugins", plugin] : ["plugins", plugin]; };
  function opsFor(c, plugin, key, change) {
    var ops = [];
    targets(c).forEach(function (t) {
      var before = c.value(plugin, key, t), after = change(before, t);
      var size = function (v) { return v && typeof v === "object" ? Object.keys(v).length : v === undefined ? 0 : 1; };
      if (after === undefined || (!size(before) && !size(after)) || T.same(before, after)) return;
      ops.push({path: pathOf(t, plugin), key: key, value: after});
    });
    return ops;
  }
  // said with the result: a profile that has its own value doesn't follow a change made for every profile
  function keeps(c, ops) {
    if (!scope.all) return "";
    var names = [];
    ops.forEach(function (o) { c.overriding(o.path[1], o.key).forEach(function (n) { if (names.indexOf(n) < 0) names.push(n); }); });
    return names.length ? " " + names.join(", ") + (names.length > 1 ? " keep their own values." : " keeps its own value.") : "";
  }

  // ---- saving
  var dialog = null;
  var WHAT = {skill: "Skill", title: "Title", place: "Location", setting: "Setting", text: "Selection"};
  function show(kind, title, body) {
    if (dialog) dialog.remove();
    var close = el("button", {type: "button", "class": "x", "aria-label": "Close"}, "✕");
    dialog = el("dialog", {id: "editdlg", "aria-labelledby": "editdlg-kind editdlg-h"},
      [el("div", {"class": "dlg-head"}, [el("span", {id: "editdlg-kind", "class": "kind kind-" + kind}, WHAT[kind]),
        el("h2", {id: "editdlg-h"}, title), close]), el("div", {"class": "dlg-body"}, body)]);
    close.addEventListener("click", function () { dialog.close(); });
    dialog.addEventListener("keydown", function (e) { e.stopPropagation(); });
    document.body.append(dialog);
    dialog.showModal();
  }
  async function rescore() {
    var server = window.RTK_SERVER, day = window.profileEditDay && window.profileEditDay();
    if (!server || !server.api || !day) return " Scores change when the day is rebuilt; what matches changes for jobs checked from now on.";
    var res = await server.api("POST", "/api/command", JSON.stringify({name: "rebuild", day: day}));
    if (!res.ok) return " Rebuild the day to see it: something else is running.";
    for (var i = 0; i < 240; i++) {
      await new Promise(function (r) { setTimeout(r, 500); });
      var s = await (await server.api("GET", "/api/command")).json();
      if (!s.running) break;
    }
    delete window.JOBWATCH[day];
    await window.profileEditShow(day);
    return " This day was re-scored; what matches changes for jobs checked from now on.";
  }
  function rewrite(ops, message) {
    return function (before) {
      var after = T.applyOps(before, ops);
      if (!T.same(T.applyOpsToData(T.tomlParse(before), ops), T.tomlParse(after))) throw new T.Refusal("the edited file wouldn't read back as intended");
      return message ? T.addChangelog(after, message, today()).text : after;
    };
  }
  function done(message, undo) {
    recolour();
    return rescore().then(function (note) {
      window.toast(message + note, function () {
        undo().then(function () { recolour(); return rescore(); }).then(function (n) { window.toast("Undone." + n); }, fail);
      });
    });
  }
  async function save(c, ops, message) {
    if (!ops.length) return window.toast("Already set.");
    var full = message + (scope.all ? "" : " (" + targets(c).join(", ") + ")");
    if (!c.loc) return snippet(ops, "toolkit.toml");
    var undo;
    try { undo = await changeFile("config", rewrite(ops, full)); }
    catch (e) {
      if (!(e instanceof T.Refusal || e instanceof T.TomlError)) throw e;
      window.toast("Not saved: " + e.message);
      return snippet(ops, "toolkit.toml");
    }
    return done(full + " Saved to toolkit.toml." + keeps(c, ops), undo);
  }
  function snippet(ops, name) {
    var text = T.applyOps("", ops);
    var copy = button("Copy", {"class": "btn sm primary"}, function () { navigator.clipboard.writeText(text).then(function () { copy.textContent = "Copied"; }); });
    show("setting", "Add this to " + name, [el("p", {}, "Your files aren't connected, so this page can't save. Connect your folder under Files, or paste these in place of the same settings."),
      el("pre", {tabindex: "0"}, text), copy]);
  }

  // ---- skills
  var LISTS = [["skills", "my_skills"], ["skills", "common_skills"], ["stack", "reject_on_title"]];
  var TABLES = [["stack", "dealbreakers"], ["stack", "less_preferred"], ["stack", "flags"]];
  var CHOICES = [["have", "I have this", "Counts toward a job's score."],
    ["breaker", "Deal breaker", "A job that requires it is rejected."],
    ["none", "Less preferred", "You'd rather not, or have little or no experience. Kept, listed below the main matches."],
    ["clear", "Say nothing about it", "Removed from all of the above."]];
  var keyIn = function (table, name) { return Object.keys(table || {}).filter(function (k) { return lc(k) === lc(name); })[0]; };
  function stateOf(c, name) {
    if (keyIn(c.value("stack", "dealbreakers"), name)) return "breaker";
    if (keyIn(c.value("stack", "less_preferred"), name)) return "none";
    return hasIn(c.value("skills", "my_skills"), name) || hasIn(c.value("skills", "common_skills"), name) ? "have" : "clear";
  }
  function skillOps(c, name, choice) {
    var ops = [];
    LISTS.forEach(function (l) {
      ops = ops.concat(opsFor(c, l[0], l[1], function (list, t) {
        if (list === undefined) return undefined;
        var common = hasIn(c.value("skills", "common_skills", t), name);
        if (choice === "have" && l[1] === "common_skills" && common) return list;
        if (choice === "have" && l[1] === "my_skills" && !common) return hasIn(list, name) ? list : list.concat(name);
        return without(list, name);
      }));
    });
    TABLES.forEach(function (tb) {
      var wanted = (choice === "breaker" && tb[1] === "dealbreakers") || (choice === "none" && tb[1] === "less_preferred");
      if (tb[1] === "flags" && choice === "clear") return;  // a flag is only a chip on the card
      ops = ops.concat(opsFor(c, tb[0], tb[1], function (table) {
        var old = keyIn(table, name), next = {};
        Object.keys(table || {}).forEach(function (k) { if (lc(k) !== lc(name)) next[k] = table[k]; });
        if (wanted) next[old || name] = old ? table[old] : pattern(name);
        return next;
      }));
    });
    return ops;
  }
  async function openSkill(name) {
    var c = await config(), current = c.loc ? stateOf(c, name) : "";
    var buttons = CHOICES.map(function (ch) {
      return button([el("strong", {}, ch[1]), " · " + ch[2]], {"class": "btn", "data-choice": ch[0], "aria-pressed": String(current === ch[0])}, function () {
        if (!targets(c).length) return;
        dialog.close();
        save(c, skillOps(c, name, ch[0]), name + ": " + ch[1].toLowerCase() + ".").catch(fail);
      });
    });
    show("skill", name, [el("p", {"class": "t-muted"}, "This changes which jobs match and how they score. It doesn't change your resume."),
      scopeBox(c), el("div", {"class": "choices"}, buttons)]);
  }

  // ---- title words and phrases
  function titleChange(c, word, key, remove) {
    var other = key === "area_words" ? "exclude_words" : "area_words";
    var change = function (list) { return list === undefined ? undefined : remove ? without(list, word) : hasIn(list, word) ? list : list.concat(word); };
    var ops = opsFor(c, "title", key, change);
    if (!remove) ops = ops.concat(opsFor(c, "title", other, function (list) { return list === undefined ? undefined : without(list, word); }));
    return ops;
  }
  async function openTitle(title) {
    var c = await config();
    var words = title.split(/[^A-Za-z0-9+#.]+/).map(function (w) { return lc(w).replace(/^\.+|\.+$/g, ""); }).filter(function (w) { return w.length > 1; });
    var choices = words.concat(words.slice(1).map(function (w, i) { return words[i] + " " + w; }), words.length > 2 && words.length < 6 ? [words.join(" ")] : [])
      .filter(function (w, i, all) { return all.indexOf(w) === i; });
    function row(word) {
      var make = function (label, key) {
        var isOn = hasIn(c.value("title", key), word);
        return button(label, {"data-word": word, "data-list": key, "aria-pressed": String(isOn), "aria-label": label + " titles with " + word}, function () {
          if (!targets(c).length) return;
          if (!c.value("title", key)) return window.toast("Your title words couldn't be read: rebuild a day first.");
          dialog.close();
          save(c, titleChange(c, word, key, isOn), "Title words: “" + word + "” " + (isOn ? "no longer " : "") + lc(label) + ".").catch(fail);
        });
      };
      return el("div", {"class": "word"}, [el("span", {}, word), el("span", {}, [make("Wanted", "area_words"), " ", make("Excluded", "exclude_words")])]);
    }
    var rows = el("div", {}, choices.map(row));
    var input = el("input", {type: "text", id: "editphrase", "aria-label": "A word or phrase of your own", placeholder: "e.g. platform engineer"});
    var add = button("Add", {id: "editphrase-add"}, function () {
      var v = lc(input.value).replace(/\s+/g, " ").trim();
      if (!v) return input.focus();
      rows.prepend(row(v));
      input.value = "";
    });
    input.addEventListener("keydown", function (e) { if (e.key === "Enter") { e.preventDefault(); add.click(); } });
    show("title", title, [el("p", {"class": "t-muted"}, "A title passes with a wanted word and a role word, and no excluded word. A phrase matches the words together."),
      scopeBox(c), el("div", {"class": "line"}, [input, add]), rows]);
  }

  // ---- location
  async function applicant(ask) {
    if (!CONN.home || !(await permitted(CONN.home, ask !== false))) return null;
    try {
      var dir = await CONN.home.getDirectoryHandle("reference"), file = await dir.getFileHandle("applicant-profile.toml");
      var text = await read(file);
      return {loc: {file: file, dir: dir, name: "applicant-profile.toml"}, data: T.tomlParse(text)};
    } catch (e) { return null; }
  }
  async function saveApplicant(me, key, list, message) {
    var ops = [{path: ["location"], key: key, value: list}];
    if (!me) return snippet(ops, APPLICANT);
    var before = await read(me.loc.file), after = rewrite(ops)(before);
    await datedCopy(me.loc, before, today());
    await writeText(me.loc.file, after);
    return done(message + " Saved to " + APPLICANT + ".", async function () {
      if (await read(me.loc.file) !== after) throw new Error(APPLICANT + " changed since, so it wasn't undone.");
      await writeText(me.loc.file, before);
    });
  }
  function listEditor(me, key, label, hint, clean, filled) {
    var list = ((me && me.data.location) || {})[key] || [];
    var input = el("input", {type: "text", "aria-label": "Add to " + label.toLowerCase(), placeholder: hint});
    input.value = clean(filled || "");
    var put = function (next, message) { dialog.close(); saveApplicant(me, key, next, message).catch(fail); };
    var add = button("Add", {"data-add": key}, function () {
      var v = clean(input.value);
      if (!v) return input.focus();
      put(hasIn(list, v) ? list : list.concat(v), label + ": added " + v + ".");
    });
    input.addEventListener("keydown", function (e) { if (e.key === "Enter") { e.preventDefault(); add.click(); } });
    return el("fieldset", {}, [el("legend", {}, label), el("div", {"class": "line"}, list.map(function (v) {
      return button(v + " ✕", {"class": "chip", "aria-label": "Remove " + v}, function () { put(without(list, v), label + ": removed " + v + "."); });
    })), el("div", {"class": "line"}, [input, add])]);
  }
  async function openLocation(place, picked) {
    var c = await config(), me = await applicant();
    var parts = [el("p", {"class": "t-muted"}, "Where a job may be, and where you can work from."), scopeBox(c)];
    if (place) parts.push(el("div", {"class": "line"}, button("Treat “" + place + "” as in the US", {"data-us": ""}, function () {
      if (!targets(c).length) return;
      dialog.close();
      var rx = "(?i)" + escaped(place);
      save(c, opsFor(c, "us_location", "us_patterns", function (list) { return (list || []).indexOf(rx) >= 0 ? list : (list || []).concat(rx); }),
        "“" + place + "” counts as the US.").catch(fail);
    })));
    var reject = c.value("eligibility", "reject_excluded") !== false;
    var box = el("input", {type: "checkbox", id: "editreject"});
    box.checked = reject;
    box.addEventListener("change", function () {
      if (!targets(c).length) { box.checked = reject; return; }
      var next = box.checked;
      dialog.close();
      save(c, opsFor(c, "eligibility", "reject_excluded", function () { return next; }),
        next ? "Jobs that rule your states out are rejected." : "Jobs that rule your states out are kept, with a warning.").catch(fail);
    });
    parts.push(el("div", {"class": "line"}, el("label", {}, [box, " Reject jobs that rule your states out"])));
    if (me) {
      parts.push(el("p", {"class": "t-muted"}, "These two are shared by every profile."));
      parts.push(listEditor(me, "home_states", "Home states", "e.g. OR", function (v) { v = v.trim().toUpperCase(); return /^[A-Z]{2}$/.test(v) ? v : ""; }, picked));
      parts.push(listEditor(me, "commute_area", "Places you can commute to", "e.g. Portland, OR", function (v) { return v.trim(); }, picked));
    } else parts.push(el("p", {"class": "t-muted"}, "Connect your folder under Files to change your home states and commute places (" + APPLICANT + ")."));
    show("place", place || "Location rules", parts);
  }

  // ---- the two warnings that are a score or a label
  async function openNumbers(title, about, plugin, fields) {
    var c = await config();
    var inputs = fields.map(function (f) {
      var i = el("input", {type: "number", min: "0", max: "50", step: f.step || "1", id: "edit-" + f.key});
      var now = c.value(plugin, f.key);
      i.value = now === undefined ? "" : now;
      return {key: f.key, input: i, row: el("div", {"class": "line"}, [el("label", {"for": "edit-" + f.key}, f.label), i])};
    });
    var go = button("Save", {"class": "btn sm primary", id: "editnumbers"}, function () {
      if (!targets(c).length) return;
      var ops = [];
      for (var n = 0; n < inputs.length; n++) {
        var raw = inputs[n].input.value, v = Number(raw);
        if (raw === "" || !(v >= 0 && v <= 50)) return inputs[n].input.focus();
        ops = ops.concat(opsFor(c, plugin, inputs[n].key, function () { return v; }));
      }
      dialog.close();
      save(c, ops, title + " changed.").catch(fail);
    });
    show("setting", title, [el("p", {"class": "t-muted"}, about), scopeBox(c)].concat(inputs.map(function (x) { return x.row; }), go));
  }
  function openRequired() {
    openNumbers("No required section", "A posting with no requirements section has its whole text checked for your stack, and loses some points.",
      "required_section", [{key: "penalty_no_required_section", label: "Points taken off"}]);
  }
  function openLabor() {
    openNumbers("Green-card (PERM) ads", "Each sign of a labor-certification notice adds weight. These are the totals at which a posting is labeled.",
      "labor_cert", [{key: "possible_at", label: "Possibly one at", step: "0.5"}, {key: "likely_at", label: "Likely one at", step: "0.5"}]);
  }
})();
