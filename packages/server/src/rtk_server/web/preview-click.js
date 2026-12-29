// Click a part of the editor's page preview to open what controls it: a setting, or its line in the text.
// The preview frame runs no scripts; everything here is attached to it from the editor. It reads the editor's
// own markup (#preview, #text, the tabs and .field[data-key]), so the editor needs no code for it.
(function () {
  "use strict";
  var frame = document.getElementById("preview");
  if (!frame) return;
  var TYPE = ["body_size", "line_height"];
  // [selector, what it is, the settings that change it]; the first selector an element matches wins
  var PARTS = [
    ["h1 .role, h1, header .name", "Name", ["name_size", "header", "font", "accent", "top_rule"]],
    ["header .contact", "Contact details", ["header"]],
    ["h2", "Section heading", ["heading_style", "heading_mark", "section_space", "accent", "sections"]],
    [".summary", "Summary", ["summary_chars"].concat(TYPE)],
    [".sec-experience .role-head", "Position", ["positions_max", "role_line"]],
    [".sec-experience .dates", "Dates", ["dates_side", "require_dates_caps"]],
    [".sec-experience li", "Bullet", ["bullet", "bullets_per_role", "exact_bullets", "bullet_chars", "vary_opening_verbs", "no_first_person", "banned"].concat(TYPE)],
    [".skills li", "Skills line", ["skills_lines", "skills_per_line_max", "skill_line_chars", "bullet"].concat(TYPE)],
    [".sec-skills, .sec-education", "Skills and education", ["columns", "order", "section_shade", "section_space"]],
    [".sec-summary, .sec-experience", "Section", ["sections", "order", "columns", "section_space"]],
    ["li", "Bullet", ["bullet", "bullets_min", "bullets_max"].concat(TYPE)],
    [".date, .to, .signoff, .signname", "Date, address or sign-off", ["section_space"].concat(TYPE)],
    ["#content > p", "Paragraph", ["paragraphs_max", "min_words", "max_words", "no_first_person", "banned"].concat(TYPE)],
    [".page", "Page", ["margin_side", "margin_top", "paper", "pages", "columns", "order", "total_chars"]]
  ];

  var style = document.createElement("style");
  style.textContent = ".field.rk-found{outline:2px solid var(--accent);outline-offset:-2px;background:var(--accent-soft)}" +
    "#rk-choose{position:absolute;left:var(--s3);right:var(--s3);top:var(--s3);z-index:5;padding:var(--s3);display:flex;flex-wrap:wrap;gap:var(--s2);align-items:center;" +
    "background:var(--card);color:var(--ink);border:1px solid var(--line-strong);border-radius:var(--r);box-shadow:var(--shadow-sm)}" +
    "#rk-choose strong{flex-basis:100%;font-size:var(--fs-small)}" +
    "#rk-hint{margin:0 0 var(--s2);padding:0 var(--s2);font-size:var(--fs-xs);color:var(--muted)}";
  document.head.append(style);
  var hint = document.createElement("p");
  hint.id = "rk-hint";
  hint.textContent = "Click a part of the page (or Tab to it and press Enter) to change it.";
  frame.before(hint);

  var chooser = null;
  function close(back) {
    if (!chooser) return;
    chooser.remove();
    chooser = null;
    if (back && back.isConnected) back.focus();
  }

  // ---- where a part leads
  var bare = function (s) { return s.toLowerCase().replace(/[^a-z0-9]+/g, ""); };
  function textLine(node) {
    var want = bare(node.textContent);
    if (want.length < 3 || node.matches(".page, section")) return null;
    var lines = document.getElementById("text").value.split("\n"), keys = lines.map(bare);
    var find = function (ok) { for (var i = 0; i < keys.length; i++) if (ok(keys[i])) return i; return -1; };
    var i = find(function (k) { return k === want; });
    if (i < 0) i = find(function (k) { return k.indexOf(want.slice(0, 40)) >= 0; });
    if (i < 0) i = find(function (k) { return k.length > 15 && want.indexOf(k) >= 0; });  // wrapped in the file
    if (i < 0) return null;
    var start = lines.slice(0, i).join("\n").length + (i ? 1 : 0);
    return [start, start + lines[i].length];
  }
  function fieldFor(key) {
    var field = document.querySelector('.field[data-key="' + key + '"]');
    var pane = field && field.closest('[role="tabpanel"]');
    var tab = pane && document.getElementById(pane.getAttribute("aria-labelledby"));
    return tab && !tab.hidden ? {field: field, tab: tab, key: key} : null;
  }
  function fieldName(field) {
    var label = field.querySelector(".flabel");
    var own = label && label.firstChild && label.firstChild.nodeType === 3 ? label.firstChild.textContent : "";
    return (own || field.textContent).trim();
  }
  function toField(to) {
    document.querySelectorAll(".rk-found").forEach(function (f) { f.classList.remove("rk-found"); });
    to.tab.click();
    to.field.classList.add("rk-found");
    to.field.scrollIntoView({block: "center"});
    var first = to.field.querySelector("button:not(.undo):not(:disabled), input:not(:disabled), textarea, [tabindex]");
    if (first) first.focus({preventScroll: true});
  }
  function toText(range) {
    var text = document.getElementById("text");
    document.getElementById("t-text").click();
    text.blur();
    text.setSelectionRange(range[0], range[0]);
    text.focus();  // focusing scrolls to the caret
    text.setSelectionRange(range[0], range[1]);
  }

  function open(node) {
    close();
    var part = PARTS[Number(node.getAttribute("data-rk-part"))];
    var choices = part[2].map(fieldFor).filter(Boolean).map(function (to) {
      return {key: to.key, label: fieldName(to.field), go: function () { toField(to); }};
    });
    var range = textLine(node);
    if (range) choices.unshift({key: "text", label: "Edit the text", go: function () { toText(range); }});
    if (choices.length === 1) return choices[0].go();
    if (!choices.length) return;
    chooser = document.createElement("div");
    chooser.id = "rk-choose";
    chooser.setAttribute("role", "dialog");
    chooser.setAttribute("aria-label", part[1] + ": what to change");
    var title = document.createElement("strong");
    title.textContent = part[1] + ": what to change";
    chooser.append(title);
    choices.concat([{key: "close", label: "Close", go: function () { node.focus(); }}]).forEach(function (c) {
      var b = document.createElement("button");
      b.type = "button";
      b.className = "btn sm" + (c.key === "close" ? " quiet" : "");
      b.setAttribute("data-go", c.key);
      b.textContent = c.label;
      b.addEventListener("click", function () { close(); c.go(); });
      chooser.append(b);
    });
    chooser.addEventListener("keydown", function (e) { if (e.key === "Escape") close(node); });
    frame.parentElement.append(chooser);
    chooser.querySelector("button").focus();
  }

  // ---- the frame is redrawn on every change: mark its parts each time it loads
  function wire() {
    var d = frame.contentDocument;
    if (!d || !d.querySelector(".page")) return;
    close();
    var content = d.getElementById("content");
    if (content) content.setAttribute("contenteditable", "false");  // edits there would be lost
    PARTS.forEach(function (part, i) {
      d.querySelectorAll(part[0]).forEach(function (node) {
        if (node.hasAttribute("data-rk-part")) return;
        node.setAttribute("data-rk-part", i);
        node.setAttribute("tabindex", "0");
        node.setAttribute("title", part[1] + ": click to change");
      });
    });
    var look = d.createElement("style");
    look.textContent = "[data-rk-part]{cursor:pointer}[data-rk-part]:hover:not(:has([data-rk-part]:hover)),[data-rk-part]:focus-visible{outline:2px solid #4a7fe0;outline-offset:1px}";
    d.head.append(look);
    var at = function (e) { return e.target.closest && e.target.closest("[data-rk-part]"); };
    d.addEventListener("click", function (e) {
      var node = at(e);
      e.preventDefault();  // a link in the page must not navigate the preview
      if (node) open(node);
    });
    d.addEventListener("keydown", function (e) {
      if (e.key === "Escape") return close();
      var node = at(e);
      if (!node || (e.key !== "Enter" && e.key !== " ")) return;
      e.preventDefault();
      open(node);
    });
  }
  frame.addEventListener("load", wire);
  wire();
})();
