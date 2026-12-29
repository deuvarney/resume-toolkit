// The demo's stand-in for the toolkit's renderer and checker, shared by the document editor and Prepare.
// The page is the real classic format's own stylesheet (data/rules.js carries it); the content rules are
// estimates: text is trimmed or reworded here and marked, where the real toolkit leaves the writing to you
// or your agent. Text is escaped before it reaches the page. No request is made.
(function () {
  "use strict";
  var BOOK = window.DEMO_RULES || {profiles: [], fields: {resume: [], letter: []}, templates: {}};
  var RKEY = "jobwatch.demo.rules", DKEY = "jobwatch.demo.docs";
  var SECTIONS = ["SUMMARY", "EXPERIENCE", "SKILLS", "EDUCATION"];
  var BUDGET = {summary_chars: 550, skill_line_chars: 113, total_chars: 3650, bullet_chars: [220, 200, 170]};
  var FILLER = /\b(significantly|sophisticated|rigorously|seamlessly|elegant|comprehensive|mission-critical|cutting-edge|robust|diverse|numerous|essential)\b/i;
  var VERBS = ["Delivered", "Shipped", "Drove", "Launched", "Established", "Rebuilt", "Created", "Ran"];
  var BULLET = /^[➢*●•-]\s*/;

  var read = function (key) { try { return JSON.parse(localStorage.getItem(key)) || {}; } catch (e) { return {}; } };
  var write = function (key, value) { try { localStorage.setItem(key, JSON.stringify(value)); } catch (e) { /* storage blocked */ } };
  var store = function () { var s = read(RKEY); return {mine: s.mine || [], use: s.use || {}}; };
  var profiles = function () { return BOOK.profiles.concat(store().mine); };
  var byId = function (id) { return profiles().filter(function (p) { return p.id === id; })[0]; };
  function use(path, id) { var s = store(); s.use[path] = id; write(RKEY, s); }
  function keepDocument(path, text) { var d = read(DKEY); d[path] = text; write(DKEY, d); }

  var esc = function (s) { return String(s).replace(/&/g, "&amp;").replace(/</g, "&lt;").replace(/>/g, "&gt;"); };
  var safe = function (v) { return String(v).replace(/[^A-Za-z0-9 #.\-▸◆•➢–]/g, ""); };

  var columns = function (tracks, main, side) {
    return "#content{display:grid;grid-template-columns:" + tracks + ";column-gap:.25in;align-content:start}" +
      "#content>header,#content>.sec-summary{grid-column:1/-1}#content>.sec-experience{grid-column:" + main + ";grid-row:3}" +
      "#content>.sec-side{display:block!important;grid-column:" + side + ";grid-row:3}" +
      "#content li{padding-left:.18in}#content .sec-experience{min-width:0}";
  };
  var TINT = "color-mix(in srgb,var(--blue) 10%,#fff)";
  var shade = function (side, pad, column, clear) {
    var edge = "calc(" + pad + "in + " + column + ")";
    return ".page{background:linear-gradient(to " + (side === "left" ? "right" : "left") + "," + TINT + " " + edge + ",#fff " + edge + ")}" +
      ".page::before{" + side + ":calc(" + pad + "in + " + clear + ")}";
  };
  var sidebar = function (d) {
    var side = d.columns === "skills-left" ? "left" : "right", main = side === "left" ? 2 : 1;
    var pad = d.margin_side === undefined ? (side === "left" ? 0.95 : 0.6) : d.margin_side;
    return shade(side, pad, "2.22in", "2.35in") + "#content>header,#content>.sec-summary{grid-column:" + main + "}" +
      "#content>.sec-side{grid-row:1/span 60}.sec-skills,.sec-education{background:none;padding:0}header .contact{font-size:9pt}";
  };
  var flex = "#content{display:flex;flex-direction:column}.sec-experience{order:1}";
  var LAYOUT_CSS = {
    "columns:skills-right": columns("minmax(0,1fr) 2.1in", 1, 2),
    "columns:skills-left": columns("2.1in minmax(0,1fr)", 2, 1),
    "order:skills-first": flex + ".sec-education{order:2}",
    "order:education-first": flex + ".sec-skills{order:2}",
    "header:center": "header{text-align:center}",
    "header:right": "header{text-align:right}",
    "header:band": "header{background:var(--blue);padding:.12in .15in;margin:0 -.15in}header h1,header h1 .role,header .sep,header .contact{color:#fff}",
    "heading_mark:rule": "h2{border-bottom:1px solid var(--blue);padding-bottom:3px}",
    "heading_mark:bar": "h2{border-left:4px solid var(--blue);padding-left:6px}",
    "dates_side:right": ".sec-experience .dates{float:right;margin:-15pt 0 0}.sec-experience ul{clear:both;padding-top:3px}",
    "role_line:line": ".sec-experience .role-head,.sec-experience .dates,.sec-experience ul{border-left:2px solid var(--blue);padding-left:.13in}.sec-experience .dates{margin:0;padding-bottom:4px}",
    "section_shade:true": ".sec-skills,.sec-education{background:color-mix(in srgb,var(--blue) 10%,#fff);padding:0 .1in .05in}"
  };

  var LETTER_CSS = {
    "header:center": "header{text-align:center}",
    "header:right": "header{text-align:right}",
    "header:band": "header{background:var(--blue);padding:.14in .18in;margin:0 -.18in}header .name,header .contact,header .sep{color:#fff}",
    "header:side": "#content{display:grid;grid-template-columns:1.65in minmax(0,1fr);column-gap:.3in;align-content:start}" +
      "#content>header{grid-column:1;grid-row:1/span 60}#content>:not(header){grid-column:2}" +
      "header .contact{overflow-wrap:anywhere}header .sep{display:block;height:0;overflow:hidden}header .contact{font-size:9pt}",
    "heading_mark:rule": "header{border-bottom:2px solid var(--blue);padding-bottom:8px}",
    "heading_mark:bar": "header{border-left:4px solid var(--blue);padding-left:10px}"
  };

  // The same CSS as rules.design_css in rtk-documents (a test compares the two).
  function designCss(d, kind) {
    var css = [], root = [], num = function (k) { return Number(d[k]); };
    if (d.accent) css.push(":root{--blue:" + safe(d.accent) + "}");
    if (d.font) root.push("--font:\"" + safe(d.font) + "\",Arial,sans-serif");
    if (d.body_size) root.push("--body:" + num("body_size") + "pt");
    if (root.length) {
      css.push("html:root,html.fallback{" + root.join(";") + "}");
      if (d.font) css.push("body{font-family:var(--font)}");
    }
    if (d.line_height) css.push("p,li{line-height:" + num("line_height") + "}");
    if (d.name_size) css.push("h1,html.fallback h1,.name,.signname{font-size:" + num("name_size") + "pt}");
    if (d.margin_side) css.push(".page{padding-left:" + num("margin_side") + "in;padding-right:" + num("margin_side") + "in}.page::before{left:" + num("margin_side") + "in;right:" + num("margin_side") + "in}");
    if (d.margin_top) css.push(".page{padding-top:" + num("margin_top") + "in}.page::before{top:" + num("margin_top") + "in}");
    if (d.bullet) css.push(kind === "letter" ? "li::marker{content:\"" + safe(d.bullet) + "  \"}" : "li::before{content:\"" + safe(d.bullet) + "\"}");
    if (d.heading_style === "uppercase") css.push("h2{font-variant:normal;text-transform:uppercase;font-size:11.5pt}");
    else if (d.heading_style === "plain") css.push("h2{font-variant:normal}");
    if (d.top_rule === false) css.push(".page::before{display:none}header{padding-top:0}");
    if (d.paper === "a4") css.push("@page{size:A4}.page{width:210mm;height:297mm}@media print{.page{height:auto;min-height:297mm}}");
    if (kind === "letter") {
      if (d.margin_top) css.push("header{padding-top:.2in}");
      if (d.section_space) css.push("p,ul{margin-bottom:" + num("section_space") + "pt}header p{margin-bottom:0}");
      ["header", "heading_mark"].forEach(function (k) { css.push(LETTER_CSS[k + ":" + d[k]] || ""); });
      if (d.top_rule === false) css.push("header{padding-top:0}");
      if (d.section_shade && d.header === "side") css.push(shade("left", d.margin_side === undefined ? 1 : d.margin_side, "1.8in", "1.95in"));
    } else {
      if (d.section_space) css.push("h2{margin-top:" + num("section_space") + "pt}");
      ["columns", "order", "header", "heading_mark", "dates_side", "role_line", "section_shade"].forEach(function (k) {
        if (k === "order" && d.columns && d.columns !== "one") return;  // columns place the sections themselves
        css.push(LAYOUT_CSS[k + ":" + d[k]] || "");
      });
      if (d.section_shade && d.columns && d.columns !== "one") css.push(sidebar(d));
    }
    return css.join("");
  }

  var MARKS = "mark{background:#fff1bf;color:inherit;padding:0}mark.flag{background:#ffd9d6}.todo{color:#8a5a00;background:#fff7dd;font-style:italic}" +
    "@media print{mark,mark.flag{background:none}}";

  function page(kind, content, design) {
    var tpl = (BOOK.templates || {})[kind] || "<!doctype html><html><head></head><body><div class=\"page\" id=\"page\"><div id=\"content\">{{CONTENT}}</div></div></body></html>";
    return tpl.replace("{{TITLE}}", "Preview").replace("{{CONTENT}}", function () { return content; })
      .replace("</head>", function () { return "<style>" + MARKS + designCss(design, kind) + "</style></head>"; });
  }

  // cut at a word boundary so that the text and its "…" fit in `limit`
  function trim(text, limit) {
    if (!limit || text.length <= limit) return text;
    var cut = text.slice(0, Math.max(0, limit - 1)), at = cut.lastIndexOf(" ");
    return (at > 0 ? cut.slice(0, at) : cut).replace(/[,;:]$/, "") + "…";
  }
  var upperFirst = function (s) { return s.charAt(0).toUpperCase() + s.slice(1); };
  function thirdPerson(text) {
    var out = text.replace(/\bat my best\b/gi, "strongest when").replace(/(^|[.!?] )I(?:'m|'ve| am| have)? +(\w)/g, function (m, a, b) { return a + b.toUpperCase(); })
      .replace(/\bI(?:'m|'ve)? +/g, "").replace(/\bmy\b/g, "the").replace(/\bMy\b/g, "The").replace(/\bme\b/g, "the team");
    return upperFirst(out);
  }
  var firstPerson = /\b(I|I'm|I've|me|my|My)\b/;
  var titleCase = function (s) { return s.replace(/[A-Za-z]+/g, function (w) { return w.charAt(0) + w.slice(1).toLowerCase(); }); };
  var at = function (values, i) { return values && values.length ? values[Math.min(Math.max(i, 0), values.length - 1)] : 0; };

  // words the rules say to avoid, marked in place (in text that is already escaped)
  function flagWords(html, words) {
    (words || []).forEach(function (w) {
      var rx = new RegExp("\\b(" + String(esc(w)).replace(/[.*+?^${}()|[\]\\]/g, "\\$&") + ")\\b", "gi");
      html = html.replace(rx, "<mark class=flag>$1</mark>");
    });
    return html;
  }

  function parse(text) {
    var head = [], sections = {}, order = [], now = "";
    String(text).split("\n").forEach(function (raw, i) {
      var line = raw.trim();
      if (!line) return;
      if (SECTIONS.indexOf(line) >= 0) { now = line; if (!sections[now]) { sections[now] = []; order.push(now); } return; }
      if (now) sections[now].push({text: line, at: i}); else head.push(line);
    });
    return {head: head, sections: sections, order: order};
  }
  var isDate = function (s) { return /\b(19|20)\d\d\b/.test(s) && !/\|/.test(s); };
  function roleHead(line) {
    var dash = line.indexOf(" - "), org = dash < 0 ? line : line.slice(0, dash), title = dash < 0 ? "" : line.slice(dash + 3);
    return "<div class=\"role-head\"><b>" + org.split("|").map(function (x) { return esc(x.trim()); }).join(" | ") + "</b>" + (title ? " <i>- " + esc(title) + "</i>" : "") + "</div>";
  }

  function resume(text, R, design, opts) {
    var doc = parse(text), lengths = [], issues = [], effects = [];
    var did = function (label, what) { effects.push(label + ": " + what); };
    var check = function (where, n, limit) {
      lengths.push([where, n, limit]);
      if (limit && n > limit) issues.push({level: "error", where: where, message: n + " characters; the limit is " + limit});
    };
    var pick = function (key) { return R[key] === undefined ? BUDGET[key] : R[key]; };
    var avoid = [].concat(R.banned || [], R.shared_credit || []);
    var rewritten = 0, flagged = 0;
    var line = function (value) {  // a line of prose: first person reworded, words to avoid marked
      var changed = false;
      if (R.no_first_person && firstPerson.test(value)) { value = thirdPerson(value); changed = true; rewritten++; }
      var html = flagWords(esc(value), avoid);
      if (html.indexOf("class=flag") >= 0) flagged++;
      return changed ? "<mark title=\"Reworded: no first person\">" + html + "</mark>" : html;
    };
    String(text).split("\n").forEach(function (raw, i) {
      var f = FILLER.exec(raw);
      if (f) issues.push({level: "warn", where: "line " + (i + 1), message: "filler word \"" + f[1] + "\""});
    });

    var name = (doc.head[0] || "").split("|"), contact = doc.head[1] || "";
    var header = "<header><h1>" + esc(name[0].trim()) + (name[1] ? "<span class=\"sep\">|</span><span class=\"role\">" + esc(name.slice(1).join("|").trim()) + "</span>" : "") +
      "</h1><div class=\"contact\">" + contact.split("|").map(function (x) { return esc(x.trim()); }).join("<span class=\"sep\">|</span>") + "</div></header>";

    var want = R.sections && R.sections.length ? R.sections : null, blocks = {};

    var summary = (doc.sections.SUMMARY || []).map(function (l) { return l.text; }).join(" ");
    if (summary) {
      check("summary", summary.length, pick("summary_chars"));
      var limit = R.summary_chars, short = summary;
      if (limit && short.length > limit) {
        var sentences = short.split(/(?<=[.!?]) /);
        while (sentences.length > 1 && sentences.join(" ").length > limit) sentences.pop();
        short = trim(sentences.join(" "), limit);
        did("Summary characters", "cut from " + summary.length + " to " + short.length);
      }
      blocks.SUMMARY = "<p class=\"summary\">" + (short === summary ? line(short) : "<mark title=\"Trimmed to fit\">" + line(short) + "</mark>") + "</p>";
    }

    var roles = [];
    (doc.sections.EXPERIENCE || []).forEach(function (l) {
      if (BULLET.test(l.text)) { if (roles.length) roles[roles.length - 1].bullets.push(l); return; }
      if (isDate(l.text) && roles.length && !roles[roles.length - 1].dates) { roles[roles.length - 1].dates = l.text; return; }
      roles.push({head: l.text, dates: "", bullets: []});
    });
    if (R.positions_max && roles.length > R.positions_max) {
      did("Positions, at most", "left out " + (roles.length - R.positions_max) + " older");
      roles = roles.slice(0, R.positions_max);
    }
    var caps = R.require_dates_caps !== false, dates = 0, cut = 0, dropped = 0, added = 0, verbsChanged = 0, bulletCount = 0;
    var out = roles.map(function (r, ri) {
      var bullets = r.bullets.slice(), wanted = at(R.bullets_per_role, ri);
      if (R.bullets_per_role && bullets.length > wanted) { dropped += bullets.length - wanted; bullets = bullets.slice(0, wanted); }
      var seen = {};
      var items = bullets.map(function (l) {
        var body = l.text.replace(BULLET, ""), verb = body.split(" ")[0], key = verb.toLowerCase();
        var most = at(pick("bullet_chars"), ri);
        check("role " + (ri + 1) + ": " + body.slice(0, 24) + "…", body.length, most);
        bulletCount++;
        var swapped = false;
        if (seen[key] && R.vary_opening_verbs !== false) {
          var other = VERBS.filter(function (v) { return !seen[v.toLowerCase()]; })[0];
          if (other) { body = other + body.slice(verb.length); verb = other; key = other.toLowerCase(); swapped = true; verbsChanged++; }
        } else if (seen[key]) issues.push({level: "warn", where: "line " + (l.at + 1), message: "two bullets start with \"" + key + "\""});
        seen[key] = true;
        var shown = R.bullet_chars ? trim(body, at(R.bullet_chars, ri)) : body, trimmed = shown !== body;
        if (trimmed) cut++;
        var html = line(shown);
        if (swapped) html = html.replace(esc(verb), "<mark title=\"Verb changed\">" + esc(verb) + "</mark>");
        if (trimmed) html = "<mark title=\"Trimmed to fit\">" + html + "</mark>";
        if ((opts.moved || []).indexOf(l.text.replace(BULLET, "")) >= 0) html = "<span title=\"Moved up for this posting\">↑ </span>" + html;
        return "<li>" + html + "</li>";
      });
      if (R.bullets_per_role && R.exact_bullets !== false) {
        for (var n = items.length; n < wanted; n++) { items.push("<li class=\"todo\">One more bullet, written by you or your agent</li>"); added++; }
      }
      var when = r.dates ? (caps ? r.dates.toUpperCase() : titleCase(r.dates)) : "";
      if (when) dates++;
      return roleHead(r.head) + (when ? "<div class=\"dates\">" + esc(when) + "</div>" : "") + "<ul>" + items.join("") + "</ul>";
    });
    if (out.length) blocks.EXPERIENCE = out.join("");

    var skills = (doc.sections.SKILLS || []).map(function (l) { return l.text.replace(BULLET, ""); });
    if (R.skills_lines && skills.length > R.skills_lines) {
      did("Skills lines", "left out " + (skills.length - R.skills_lines));
      skills = skills.slice(0, R.skills_lines);
    }
    var hit = (opts.skills || []).map(function (s) { return s.toLowerCase(); }), fewer = 0;
    var rows = skills.map(function (s) {
      var colon = s.indexOf(":"), cat = colon < 0 ? "" : s.slice(0, colon), items = s.slice(colon + 1).split("|").map(function (x) { return x.trim(); });
      check("skills: " + cat, s.length + 2, pick("skill_line_chars"));
      var before = items.length;
      if (R.skills_per_line_max) items = items.slice(0, R.skills_per_line_max);
      while (R.skill_line_chars && items.length > 1 && (cat + ": " + items.join(" | ")).length + 2 > R.skill_line_chars) items.pop();
      fewer += before - items.length;
      return "<li><b>" + esc(cat) + "</b>: " + items.map(function (i) {
        var html = flagWords(esc(i), avoid);
        return hit.indexOf(i.toLowerCase().replace(/ \(.*/, "")) >= 0 ? "<mark title=\"Named in the posting\">" + html + "</mark>" : html;
      }).join(" | ") + "</li>";
    });
    if (R.skills_lines && R.exact_skills_lines !== false) {
      for (var k = rows.length; k < R.skills_lines; k++) rows.push("<li class=\"todo\">One more skills line</li>");
    }
    if (rows.length) blocks.SKILLS = "<ul class=\"skills\">" + rows.join("") + "</ul>";

    var education = (doc.sections.EDUCATION || []).map(function (l) {
      return isDate(l.text) ? "<div class=\"dates\">" + esc(caps ? l.text.toUpperCase() : titleCase(l.text)) + "</div>" : roleHead(l.text);
    });
    if (education.length) blocks.EDUCATION = "<div class=\"edu\">" + education.join("") + "</div>";

    var order = SECTIONS.filter(function (s) { return want ? want.indexOf(s) >= 0 : blocks[s]; });
    var gone = SECTIONS.filter(function (s) { return want && blocks[s] && want.indexOf(s) < 0; });
    var missing = order.filter(function (s) { return !blocks[s]; });
    if (gone.length) did("Sections it must have", "left out " + gone.map(titleCase).join(", "));
    if (missing.length) did("Sections it must have", "added a place for " + missing.map(titleCase).join(", "));
    missing.forEach(function (s) { blocks[s] = "<p class=\"todo\">Write this section (you or your agent)</p>"; issues.push({level: "error", where: s, message: "section is missing"}); });

    var part = function (s) { return "<section class=\"sec-" + s.toLowerCase() + "\"><h2>" + titleCase(s) + "</h2>" + blocks[s] + "</section>"; };
    var aside = function (s) { return s === "SKILLS" || s === "EDUCATION"; };
    var body = order.filter(function (s) { return !aside(s); }).map(part).join("") +
      "<div class=\"sec-side\" style=\"display:contents\">" + order.filter(aside).map(part).join("") + "</div>";

    check("whole resume", String(text).trim().length, pick("total_chars"));
    if (dates && R.require_dates_caps !== undefined) did("Dates in capitals", (caps ? "capitals on " : "normal case on ") + dates + " date lines");
    if (dropped) did("Bullets per position", "left out " + dropped);
    if (added) did("Exactly that many bullets", "added " + added + " empty places");
    if (cut) did("Characters per bullet", "trimmed " + cut);
    if (fewer) did("Skills per line", "left out " + fewer + " skills");
    if (R.vary_opening_verbs !== undefined) {
      did("Different opening verbs", verbsChanged ? "changed " + verbsChanged : "all " + bulletCount + " bullets " + (R.vary_opening_verbs ? "already differ" : "left as written"));
    }
    if (R.no_first_person !== undefined) did("No I, me or my", rewritten ? "reworded " + rewritten + " passages" : (R.no_first_person ? "nothing to reword" : "allowed"));
    if (avoid.length) did("Words to avoid", flagged ? "marked in " + flagged + " lines" : "none found");
    return {kind: "resume", html: page("resume", header + body, design), lengths: lengths, issues: issues, effects: effects};
  }

  function letter(text, R, design) {
    var blocks = [[]], effects = [], issues = [], lengths = [];
    String(text).split("\n").forEach(function (raw) {
      var line = raw.trim();
      if (line) blocks[blocks.length - 1].push(line); else if (blocks[blocks.length - 1].length) blocks.push([]);
    });
    blocks = blocks.filter(function (b) { return b.length; });
    var head = blocks[0] || [""], date = blocks[1] || [], to = blocks[2] || [""], body = blocks.slice(3);
    var avoid = [].concat(R.banned || [], R.shared_credit || []);
    var listed = function (b) { return b.every(function (l) { return /^[*●➢•-]\s+/.test(l); }); };
    var signoff = function (b) { return /^(sincerely|best|regards|thank you,)/i.test(b[0]) && b.length <= 2; };
    var say = function (s) {
      var html = flagWords(esc(s), avoid);
      return R.no_first_person ? html.replace(/\b(I|I'm|I've|me|my|My)\b/g, "<mark class=flag>$1</mark>") : html;
    };
    var paras = body.filter(function (b) { return !listed(b) && !signoff(b); });
    if (R.paragraphs_max && paras.length > R.paragraphs_max) {
      var drop = paras.slice(Math.max(1, R.paragraphs_max - 1), paras.length - (R.paragraphs_max > 1 ? 1 : 0));
      body = body.filter(function (b) { return drop.indexOf(b) < 0; });
      effects.push("Paragraphs, at most: left out " + drop.length);
    }
    var out = ["<header><p class=\"name\">" + esc(head[0]) + "</p>" + head.slice(1).map(function (l) {
      return "<p class=\"contact\">" + l.split("|").map(function (x) { return esc(x.trim()); }).join("<span class=\"sep\"> | </span>") + "</p>";
    }).join("") + "</header>"];
    out.push("<p class=\"date\">" + esc(date.join(" ")) + "</p>", "<p class=\"to\"><b>" + esc(to[0]) + "</b>" + to.slice(1).map(function (l) { return "<br>" + esc(l); }).join("") + "</p>");
    var words = 0;
    body.forEach(function (b) {
      if (signoff(b)) { out.push("<p class=\"signoff\">" + esc(b[0]) + "</p>" + (b[1] ? "<p class=\"signname\">" + esc(b[1]) + "</p>" : "")); return; }
      var items = listed(b) ? b.map(function (l) { return l.replace(/^[*●➢•-]\s+/, ""); }) : null;
      if (items && R.bullets_max !== undefined && items.length > R.bullets_max) {
        effects.push("Bullets, at most: left out " + (items.length - R.bullets_max));
        items = items.slice(0, R.bullets_max);
      }
      words += (items || b).join(" ").split(/\s+/).filter(Boolean).length;
      if (items) out.push("<ul>" + items.map(function (l) { return "<li>" + say(l) + "</li>"; }).join("") + "</ul>");
      else out.push("<p>" + say(b.join(" ")) + "</p>");
    });
    lengths.push(["words", words, R.max_words || 0]);
    if (R.max_words && words > R.max_words) issues.push({level: "error", where: "letter", message: words + " words, at most " + R.max_words});
    if (R.min_words && words < R.min_words) issues.push({level: "error", where: "letter", message: words + " words, at least " + R.min_words});
    if (FILLER.test(text)) issues.push({level: "warn", where: "letter", message: "filler word \"" + FILLER.exec(text)[1] + "\""});
    return {kind: "letter", html: page("letter", out.join(""), design), lengths: lengths, issues: issues, effects: effects};
  }

  function render(path, text, rules, design, opts) {
    return /cover/i.test(path) ? letter(text, rules || {}, design || {}) : resume(text, rules || {}, design || {}, opts || {});
  }
  window.DEMO_PREVIEW = {book: BOOK, render: render, designCss: designCss, store: store, profiles: profiles, byId: byId, use: use,
    keepDocument: keepDocument, save: function (s) { write(RKEY, s); }};
})();
