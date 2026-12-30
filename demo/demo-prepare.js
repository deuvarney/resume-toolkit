// The demo's simulated "Prepare application" (needs demo.js first, which provides the helpers and the tour).
// The real toolkit runs these steps on the user's machine: fetch the application form, answer from the
// answer bank, tailor the resume from the base resume, draft a cover letter, check both. Here the steps
// are staged, and the result is generated in the page from the card's own scoring data and the sample
// user's base resume (data/persona.js, built from examples/user): the tailoring is real in the small
// (bullets are reordered by how much of the posting they cover, skills lines are re-weighted, skills the
// base resume lacks are left out), but it is a sample, and says so. The resume and the letter can be
// downloaded (text, in the toolkit's own format) or saved as a PDF. Nothing is sent anywhere.
// Text from job boards is only ever put in with textContent, never as HTML.
(function () {
  "use strict";
  var demo = window.JOBWATCH_DEMO, el = demo && demo.el;
  if (!el) return;

  var lc = function (s) { return String(s || "").toLowerCase(); };
  var STEPS = [
    "Fetching the application form from the company's site…",
    "Mapping the questions to the answer bank…",
    "Tailoring the resume from the base resume…",
    "Drafting the cover letter and checking both…"
  ];
  var BUDGET = 3650;  // characters on a one-page resume (the toolkit's length budget)
  var dlg = null, persona = null;

  function dialog() {
    if (dlg) return dlg;
    dlg = el("dialog", {id: "demo-prep", "aria-labelledby": "demo-prep-h"});
    document.body.append(dlg);
    dlg.addEventListener("click", function (e) { if (e.target === dlg) dlg.close(); });
    return dlg;
  }
  function ordinalDate(d) {
    var n = d.getDate(), s = n % 10 === 1 && n !== 11 ? "st" : n % 10 === 2 && n !== 12 ? "nd" : n % 10 === 3 && n !== 13 ? "rd" : "th";
    return n + s + " " + d.toLocaleString("en-GB", {month: "long"}) + " " + d.getFullYear();
  }
  var words = function (s) { return s.trim().split(/\s+/).filter(Boolean).length; };
  var oxford = function (a) { return a.length < 3 ? a.join(" and ") : a.slice(0, -1).join(", ") + " and " + a[a.length - 1]; };
  var slug = function (s) { return String(s || "Company").replace(/[^A-Za-z0-9]+/g, "-").replace(/^-+|-+$/g, "") || "Company"; };

  // How much of the posting a piece of text covers: the posting's skills it names.
  function coverage(text, jobSkills) {
    var t = lc(text);
    return jobSkills.filter(function (s) { return t.indexOf(lc(s)) >= 0; }).length;
  }

  // ---- the documents
  function tailor(j, p) {
    var jobSkills = (j.skills || []).slice(), mine = (j.my_skills || []).slice(), lacking = (j.lacking_skills || []).slice();
    var known = {};
    p.skills.forEach(function (c) { c.items.forEach(function (i) { known[lc(i).replace(/ \(.*/, "")] = true; }); });
    var matched = jobSkills.filter(function (s) { return known[lc(s)] || mine.map(lc).indexOf(lc(s)) >= 0; });
    var shortTitle = String(j.title || "").length <= 23 && /engineer|developer/i.test(j.title || "");
    var role = shortTitle ? j.title : p.role;
    var moved = 0;
    var roles = p.roles.map(function (r, ri) {
      var scored = r.bullets.map(function (b, i) { return {text: b, at: i, score: coverage(b, jobSkills)}; });
      scored.sort(function (a, b) { return b.score - a.score || a.at - b.at; });
      scored.forEach(function (b, i) { b.moved = ri < 2 && b.at !== i && b.score > 0; if (b.moved) moved++; });
      return {head: r.head, dates: r.dates, bullets: scored};
    });
    var sentences = p.summary.split(/(?<=\.) /);
    var top = matched.slice(0, 5);
    var summary = "Senior software engineer with 9+ years building web products end to end. " +
      (top.length ? "Strongest match for the " + j.title + " role at " + j.company + ": " + oxford(top) + ". " : "") +
      sentences.slice(1, 3).join(" ");
    var isMatched = function (name) { return matched.map(lc).indexOf(lc(name).replace(/ \(.*/, "")) >= 0; };
    var skills = p.skills.map(function (c) {
      return {category: c.category, items: c.items.slice().sort(function (a, b) { return (isMatched(a) ? 0 : 1) - (isMatched(b) ? 0 : 1); })};
    });
    var t = {role: role, shortTitle: shortTitle, summary: summary, roles: roles, skills: skills, matched: matched, lacking: lacking, moved: moved};
    t.text = resumeText(t, p);
    t.chars = t.text.length;
    return t;
  }

  // The toolkit's own plain-text resume format (see examples/user/base/Resume_Base.txt).
  function resumeText(t, p) {
    var out = [p.name + " | " + t.role, p.contact, "", "SUMMARY", t.summary, "", "EXPERIENCE"];
    t.roles.forEach(function (r) {
      out.push(r.head, r.dates, "");
      r.bullets.forEach(function (b) { out.push("➢ " + b.text); });
      out.push("");
    });
    out.push("SKILLS");
    t.skills.forEach(function (c) { out.push("➢ " + c.category + ": " + c.items.join(" | ")); });
    out.push("", "EDUCATION");
    p.education.forEach(function (e) { out.push(e); });
    return out.join("\n") + "\n";
  }

  function letter(j, p) {
    var jobSkills = j.skills || [];
    var stories = p.stories.map(function (s, i) { return {text: s, at: i, score: coverage(s, jobSkills)}; })
      .sort(function (a, b) { return b.score - a.score || a.at - b.at; }).slice(0, 3);
    var need = oxford((j.my_skills && j.my_skills.length ? j.my_skills : jobSkills).slice(0, 3)) || "build and run web products";
    var paras = [
      "I am excited to apply for the " + j.title + " role at " + j.company + ". I'm a senior software engineer with nine years of building web products end to end, from the React front end to the services and data behind it. The problems your team describes in this posting are the kind I like working on, and the kind I have spent most of my career on. I enjoy roles where one person can follow a feature from the first conversation with a customer to the on-call rotation that keeps it running.",
      "Your team is looking for someone who can work across " + need + ". That's close to what I do at Acme Analytics, where I own customer-facing features from the front end down to the services and data behind them, and where I am measured on whether customers can rely on what ships. Over the last few years that has meant choosing dependable tools, writing the tests that let a team move quickly, and explaining trade-offs plainly:"
    ];
    var closing = [
      "What excites me most about " + j.company + " is the chance to bring that experience to a team that ships, and to do it in a role where the work is clearly defined and the results are visible. I work best with a small group that talks openly about what is working and what is not. I'd bring the same care for reliability, and for the people using the product, to the " + j.title + " role.",
      "Thank you for your time. I'd welcome the chance to talk about the role and how I could contribute."
    ];
    var date = ordinalDate(new Date());
    var text = [p.name, p.contact, "", date, "", "Hiring Manager", j.company, "", paras[0], "", paras[1], ""]
      .concat(stories.map(function (s) { return "* " + s.text; }), ["", closing[0], "", closing[1], "", "Sincerely,", p.name]).join("\n") + "\n";
    var count = words([paras[0], paras[1], stories.map(function (s) { return s.text; }).join(" "), closing.join(" ")].join(" "));
    return {paras: paras, stories: stories, closing: closing, date: date, text: text, count: count};
  }

  // What the downloads contain (also used by the tests).
  function buildDocuments(j, p) {
    return {
      resume: tailor(j, p).text, letter: letter(j, p).text,
      resumeName: "Resume_" + slug(j.company) + ".txt", letterName: "CoverLetter_" + slug(j.company) + ".txt"
    };
  }

  function download(name, text) {
    var url = URL.createObjectURL(new Blob([text], {type: "text/plain;charset=utf-8"}));
    var a = el("a", {href: url, download: name});
    document.body.append(a); a.click(); a.remove();
    setTimeout(function () { URL.revokeObjectURL(url); }, 1500);
  }

  // Save as PDF: a clean copy of the page in a new window, printed (the browser's own "Save as PDF").
  var PRINT_CSS = "body{margin:0;background:#fff}.dp-paper{box-sizing:border-box;width:7.5in;margin:0 auto;padding:.5in;color:#1a1a1a;font:11pt/1.4 'Avenir Next',system-ui,sans-serif}" +
    ".dp-paper p{margin:0 0 .6em}.dp-head{display:flex;justify-content:space-between;border-top:3px solid #1d4ed8;padding-top:6px;font-size:15pt}.dp-contact{color:#555;margin-bottom:4px}" +
    ".dp-sect{margin:.7em 0 .2em;color:#1d4ed8;font-variant:small-caps;font-size:12pt;border-bottom:1px solid #d6dcf0}.dp-rhead{font-weight:600}.dp-dates{color:#555;font-size:10pt}" +
    ".dp-paper ul{list-style:none;padding:0;margin:2px 0 0}.dp-paper li{position:relative;padding-left:1.1em;margin-bottom:2px}.dp-paper li:before{content:'\\27A2';position:absolute;left:0;color:#1d4ed8}" +
    ".dp-letter li:before{content:'\\25CF';font-size:7pt;top:3px}.dp-up{display:none}mark{background:none;color:inherit}@page{margin:0}";
  function savePdf(paper, name, note, html) {
    var w = window.open("", "_blank");
    if (!w) { note.textContent = "Your browser blocked the new window. Allow pop-ups for this page to save a PDF."; return; }
    var doc = w.document;
    doc.open();
    doc.write(html || "<!doctype html><meta charset='utf-8'><title></title><style>" + PRINT_CSS + "</style>" + paper.outerHTML);
    doc.close();
    doc.title = name;
    w.focus();
    setTimeout(function () { w.print(); }, 250);
  }

  // ---- the live page: the same preview as the document editor, with any rules profile. If its scripts
  // can't load, the plain page stays.
  var live = null;
  function needLive() {
    if (!live) {
      live = (window.DEMO_RULES ? Promise.resolve() : loadScript("data/rules.js"))
        .then(function () { return window.RTKUI ? null : loadScript("controls.js"); })
        .then(function () { return window.DEMO_PREVIEW ? null : loadScript("demo-preview.js"); });
    }
    return live;
  }
  function liveView(kind, path, text, paper, opts) {
    var view = el("div", {class: "dp-view"}, paper);
    var tools = el("div", {class: "dp-rules"});
    var shown = {html: ""};
    needLive().then(function () {
      var P = window.DEMO_PREVIEW, UI = window.RTKUI;
      if (!P || !UI) return;
      var pick = el("select", {"aria-label": "Rules to preview with"}, el("option", {value: "", title: "The toolkit's own limits and look"}, "No rules chosen"));
      P.profiles().filter(function (x) { return x.doc_type === kind; }).forEach(function (x) { pick.append(el("option", {value: x.id, title: x.description || ""}, x.name)); });
      pick.value = P.store().use[path] || "";
      var layouts = (P.book.layouts || {})[kind] || [];
      var layout = el("select", {"aria-label": "Layout to preview"}, el("option", {value: "", title: "Whatever the chosen rules say"}, "The rules' own layout"));
      layouts.forEach(function (x) { layout.append(el("option", {value: x.id, title: x.description}, x.name)); });
      var fit = el("p", {class: "dp-fitline", role: "status"}), did = el("ul", {class: "dp-did"});
      var about = el("p", {class: "rk-hint"}), aboutLayout = el("p", {class: "rk-hint"});
      var changed = el("div", {class: "dp-didbox"}, el("strong", {}, "What the rules changed"), did);
      var frame = el("iframe", {class: "dp-frame", title: kind === "letter" ? "Cover letter as a page" : "Resume as a page", sandbox: "allow-same-origin"});
      var edit = el("a", {class: "btn sm", href: "editor.html?path=" + encodeURIComponent(path)}, "Edit in the document editor");
      edit.addEventListener("click", function () {
        var saved = {};
        try { saved = JSON.parse(localStorage.getItem("jobwatch.demo.docs")) || {}; } catch (e) { /* none */ }
        if (saved[path] === undefined) P.keepDocument(path, text);
        P.use(path, pick.value);
      });
      function draw() {
        var profile = P.byId(pick.value) || {rules: {}, design: {}};
        var tried = layouts.filter(function (x) { return x.id === layout.value; })[0];
        var made = P.render(path, text, profile.rules, Object.assign({}, profile.design, tried && tried.design), opts);
        shown.html = made.html;
        about.textContent = profile.description || "Pick rules to see how this document would follow them.";
        aboutLayout.textContent = tried ? tried.description : "";
        aboutLayout.hidden = !tried;
        did.replaceChildren.apply(did, made.effects.map(function (t) { return el("li", {}, t); }));
        changed.hidden = !made.effects.length;
        UI.pagePreview(frame, made.html, function (got) {
          fit.textContent = UI.fitText(got);
          fit.classList.toggle("over", !!got && got.spare < 0);
        });
      }
      pick.addEventListener("change", draw);
      layout.addEventListener("change", draw);
      paper.hidden = true;
      view.append(fit, frame);
      tools.classList.add("rk-panel");
      tools.append(el("h3", {}, "Preview with rules"), el("div", {class: "rk-field"}, el("span", {}, "Rules"), pick), about);
      if (layouts.length) tools.append(el("div", {class: "rk-field"}, el("span", {}, "Layout"), layout), aboutLayout);
      tools.append(changed, edit);
      UI.select(pick);
      if (layouts.length) UI.select(layout);
      draw();
    }).catch(function () { /* the plain page is already there */ });
    return {view: view, tools: tools, shown: shown};
  }

  // ---- the tabs
  function actions(paper, name, text, note, shown) {
    var txt = el("button", {type: "button", class: "btn sm"}, "Download .txt");
    var pdf = el("button", {type: "button", class: "btn sm"}, "Save as PDF");
    txt.addEventListener("click", function () { download(name, text); note.textContent = "Downloaded " + name + ", in the toolkit's own plain-text format."; });
    pdf.addEventListener("click", function () { savePdf(paper(), name.replace(/\.txt$/, ""), note, shown && shown.html); });
    return el("div", {class: "dp-actions"}, txt, pdf);
  }

  function paperNode(t, p, matchedSet) {
    var sect = function (name) { return el("h4", {class: "dp-sect"}, name); };
    var item = function (name) { return matchedSet[lc(name).replace(/ \(.*/, "")] ? el("mark", {}, name) : name; };
    return el("div", {class: "dp-paper", role: "document", "aria-label": "Tailored resume preview"},
      el("div", {class: "dp-head"}, el("strong", {}, p.name), el("span", {}, t.role)),
      el("div", {class: "dp-contact"}, p.contact),
      sect("Summary"), el("p", {}, t.summary),
      sect("Experience"),
      t.roles.map(function (r) {
        return el("div", {class: "dp-role"}, el("div", {class: "dp-rhead"}, r.head), el("div", {class: "dp-dates"}, r.dates),
          el("ul", {}, r.bullets.map(function (b) {
            return el("li", {}, b.moved ? el("span", {class: "dp-up", title: "Moved up for this posting"}, "↑ ") : null, b.text);
          })));
      }),
      sect("Skills"),
      el("ul", {class: "dp-skills"}, t.skills.map(function (c) {
        var items = [];
        c.items.forEach(function (name, i) { if (i) items.push(" | "); items.push(item(name)); });
        return el("li", {}, el("strong", {}, c.category + ": "), items);
      })),
      sect("Education"), p.education.map(function (e) { return el("p", {}, e); }));
  }

  function resumeTab(j, p) {
    var t = tailor(j, p), set = {};
    t.matched.forEach(function (s) { set[lc(s)] = true; });
    var over = t.chars > BUDGET, note = el("p", {class: "dp-small", role: "status", "aria-live": "polite"}, "The toolkit renders this as a one-page PDF and a Word copy.");
    var paper = paperNode(t, p, set);
    var moved = [];
    t.roles.forEach(function (r) { r.bullets.forEach(function (b) { if (b.moved) moved.push(b.text); }); });
    var at = "tailored/" + slug(j.company) + "/Resume_" + slug(j.company) + ".txt";
    var page = liveView("resume", at, t.text, paper, {moved: moved, skills: t.matched});
    var changes = [
      "Summary rewritten around this posting" + (t.matched.length ? ": " + oxford(t.matched.slice(0, 5)) + " lead." : "."),
      t.moved ? t.moved + " bullet" + (t.moved === 1 ? "" : "s") + " moved up (marked ↑) because they cover more of the posting's stack." : "Bullet order kept: no bullet covers more of the posting than another.",
      "Skills lines kept at six; the items this posting names come first (highlighted).",
      t.shortTitle ? "Header retitled to “" + t.role + "” (fits on one line)." : "Header title kept: the posting's title is longer than the 23 characters that fit on one line."
    ];
    var notAdded = t.lacking.length
      ? el("p", {class: "dp-gap"}, el("strong", {}, "Not added: "), oxford(t.lacking) + ". The base resume doesn't have " + (t.lacking.length === 1 ? "it" : "them") + ", so they are left out rather than stretched.")
      : el("p", {class: "dp-gap none"}, el("strong", {}, "Not added: "), "nothing. Every skill in the posting that you have is already on the resume.");
    return el("div", {class: "dp-cols"},
      page.view,
      el("aside", {class: "dp-side"},
        page.tools,
        card(null, actions(function () { return paper; }, "Resume_" + slug(j.company) + ".txt", t.text, note, page.shown), note),
        card("What changed from the base resume", el("ul", {}, changes.map(function (c) { return el("li", {}, c); })), notAdded),
        card("Checks", el("ul", {class: "dp-checks"},
          el("li", {class: over ? "bad" : "ok"}, "One page: " + t.chars.toLocaleString() + " of " + BUDGET.toLocaleString() + " characters"),
          el("li", {class: "ok"}, "Structure: 5 / 4 / 2 bullets, 6 skills lines"),
          el("li", {class: "ok"}, "Wording: no filler words, no shared-credit phrases"),
          el("li", {class: "ok"}, "Opening verbs vary within each role")))));
  }

  function coverTab(j, p) {
    var l = letter(j, p), note = el("p", {class: "dp-small", role: "status", "aria-live": "polite"}, "Saved next to the resume in the toolkit, in the same one-page layout.");
    var paper = el("div", {class: "dp-paper dp-letter", role: "document", "aria-label": "Cover letter preview"},
      el("p", {}, el("strong", {}, p.name), el("br"), p.contact),
      el("p", {}, l.date),
      el("p", {}, "Hiring Manager", el("br"), j.company),
      el("p", {}, l.paras[0]), el("p", {}, l.paras[1]),
      el("ul", {}, l.stories.map(function (s) { return el("li", {}, s.text); })),
      el("p", {}, l.closing[0]), el("p", {}, l.closing[1]),
      el("p", {}, "Sincerely,", el("br"), p.name));
    var page = liveView("letter", "tailored/" + slug(j.company) + "/CoverLetter_" + slug(j.company) + ".txt", l.text, paper, {});
    return el("div", {class: "dp-cols"},
      page.view,
      el("aside", {class: "dp-side"},
        page.tools,
        card(null, actions(function () { return paper; }, "CoverLetter_" + slug(j.company) + ".txt", l.text, note, page.shown), note),
        card("How it was written", el("ul", {}, [
          "Follows the cover letter template: introduce first, connect the team's need to your work, then three stories with results.",
          "The stories come from your story bank: the three that cover the most of this posting's stack were picked, results unchanged.",
          "No gaps mentioned, no claim about using " + j.company + "'s products, and no location.",
          "A sentence about the company itself is left for you to add from something public you've read."
        ].map(function (c) { return el("li", {}, c); }))),
        card("Checks", el("ul", {class: "dp-checks"},
          el("li", {class: l.count >= 280 && l.count <= 340 ? "ok" : "bad"}, "Length: " + l.count + " words (target 280 to 340)"),
          el("li", {class: "ok"}, "Opens with “I am excited to apply for…”"),
          el("li", {class: "ok"}, "3 story bullets, each with a result")))));
  }

  // "<Company>" is filled in; any other <part> stays visible so it can be filled in for the job
  function filled(text, j) {
    return String(text).replace(/<Company>/g, j.company).split(/(<[^>]+>)/).map(function (part) {
      return /^<[^>]+>$/.test(part) ? el("span", {class: "dp-fill", title: "Fill this in for the job"}, part) : part;
    });
  }
  var NEEDS_YOU = /fills? this in by hand|^\s*$/i;
  function questionsTab(j, p) {
    var A = demo.answers, items = A && demo.files && demo.files.list ? A.load(j.profile) : [];
    var find = function (rx) { return items.filter(function (it) { return rx.test(it.title); })[0]; };
    var from = function (it) {
      var draft = /draft/i.test(A.getField(it.entry, "Status"));
      return [draft ? "Draft: review it" : it.source === "profile" ? "Answer bank: " + j.profile + " profile" : "Answer bank", draft ? "draft" : "ok"];
    };
    var link = (p.contact.match(/https?:\/\/\S+/) || [""])[0];
    var fallback = {auth: "Yes", spons: "No", linkedin: link, pay: "around the middle of the posted range", heard: ""};
    var pick = function (rx, key) {
      var it = find(rx), text = it ? A.answerOf(it.entry) : fallback[key];
      return {text: text, tag: it ? from(it) : ["Answer bank", "ok"]};
    };
    var rows = [["Are you legally authorized to work in the United States?", pick(/work authorization/i, "auth")],
      ["Will you now or in the future require sponsorship?", pick(/sponsorship/i, "spons")],
      ["LinkedIn profile", pick(/linkedin/i, "linkedin")]];
    var pay = pick(/pay/i, "pay");
    rows.push(["Salary expectations", {text: (j.salary ? "Posted range: " + j.salary + ". " : "No range is posted. ") + (pay.text ? "Your rule: " + pay.text : ""), tag: j.salary ? ["Rule from your answer bank", "ok"] : ["Needs you", "ask"]}]);
    var heard = pick(/how did you hear/i, "heard");
    rows.push(["How did you hear about this role?", NEEDS_YOU.test(heard.text) ? {text: "The company's job board", tag: ["Suggested: confirm it", "draft"]} : heard]);
    var why = find(/why do you want|why .*company|why this/i);
    var whyText = why ? A.answerOf(why.entry) : "";
    var essay = el("div", {class: "dp-q"}, el("strong", {}, "Why " + j.company + "?"),
      whyText ? whyText.split(/\n\s*\n/).filter(function (x) { return !/^\*\*Rules\*\*/.test(x.trim()); }).map(function (para) { return el("p", {}, filled(para, j)); })
        : [el("p", {}, el("em", {}, "Version A: "), "The " + j.title + " role is close to work I already do, and the posting is specific about what the team needs."),
          el("p", {}, el("em", {}, "Version B: "), "I like roles where I can own something from the front end to the data, and this one reads that way.")],
      el("span", {class: "dp-tag draft"}, why ? (from(why)[1] === "draft" ? "Draft: review it" : "Template" + (why.source === "profile" ? " from the " + j.profile + " profile" : "")) + ": fill in the highlighted parts" : "Drafted: pick one, then make it yours"));
    var waiting = A && demo.files && demo.files.list ? A.queue().filter(function (r) {
      try { return (JSON.parse(localStorage.getItem("jobwatch.answers.skipped")) || []).indexOf(r.type) < 0; } catch (e) { return true; }
    }) : [];
    var copier = function (question, text) {
      var b = el("button", {type: "button", class: "btn sm", "aria-label": "Copy the answer to: " + question}, "Copy");
      b.addEventListener("click", function () {
        navigator.clipboard.writeText(text).then(function () { b.textContent = "Copied"; }, function () { b.textContent = "Couldn't copy"; });
      });
      return b;
    };
    // the same groups the local server shows; editing here lasts only while the window is open
    var GROUPS = [["todo", "To answer"], ["check", "To check"], ["ready", "Ready"], ["yours", "Demographics & consent"], ["all", "All"]];
    var row = function (group, label, required, body, tag, text) {
      var head = el("div", {class: "dp-qhead"}, el("strong", {}, label), el("span", {class: "dp-tag " + (required ? "req" : "opt")}, required ? "Required" : "Optional"));
      var foot = el("div", {class: "dp-qfoot"}, tag);
      var node = el("div", {class: "dp-q" + (group === "yours" ? " noanswer" : "")}, head, body, foot);
      if (text != null) {
        var copy = copier(label, text);
        var edit = el("button", {type: "button", class: "btn sm", "aria-label": "Edit the answer to: " + label}, "Edit");
        edit.addEventListener("click", function () {
          var field = el("textarea", {rows: "3", "aria-label": "Your answer to: " + label}), keep = el("button", {type: "button", class: "btn sm primary"}, "Save answer");
          field.value = text;
          var box = el("div", {class: "dp-edit"}, field, keep, el("span", {class: "dp-small"}, "In the demo this stays only while the window is open."));
          keep.addEventListener("click", function () {
            text = field.value.trim() || text;
            var said = el("p", {}, text);
            while (head.nextSibling !== foot) head.nextSibling.remove();
            node.insertBefore(said, foot);
            var fresh = copier(label, text);
            copy.replaceWith(fresh);
            copy = fresh;
            foot.hidden = false;
          });
          foot.hidden = true;
          node.append(box);
          field.focus();
        });
        foot.append(copy, edit);
      }
      return {group: group, node: node};
    };
    var tagOf = function (t) { return el("span", {class: "dp-tag " + t[1]}, t[0]); };
    var listed = rows.map(function (r, i) {
      var group = r[1].tag[1] === "ok" && i !== 3 ? "ready" : "check";  // a pay rule is worked out per job
      return row(group, r[0], i !== 2 && i !== 4, el("p", {}, r[1].text), tagOf(r[1].tag), r[1].text);
    });
    var essayTag = essay.querySelector(".dp-tag");
    essayTag.remove();
    var essayText = [].slice.call(essay.querySelectorAll("p")).map(function (x) { return x.textContent; }).join("\n\n");
    listed.push(row("check", "Why " + j.company + "?", true, [].slice.call(essay.querySelectorAll("p")), essayTag, essayText));
    if (waiting.length) listed.push(row("todo", "Waiting for your answer (" + waiting.length + ")", false,
      el("p", {}, waiting.slice(0, 5).map(function (r) { return r.type; }).join(", ") + (waiting.length > 5 ? " and more" : "") + ". Forms ask these too, and the toolkit won't guess."),
      el("a", {class: "dp-tag ask", href: "answers.html#queue"}, "Answer them in the queue")));
    listed.push(row("yours", "Voluntary self-identification (gender, race, veteran status, disability)", false,
      el("p", {}, "Left blank on purpose."), el("span", {class: "dp-tag skip"}, "Never filled")));
    var order = GROUPS.map(function (g) { return g[0]; });
    listed.sort(function (a, b) { return order.indexOf(a.group) - order.indexOf(b.group); });

    var mine = function (key) { return listed.filter(function (x) { return key === "all" || x.group === key; }); };
    var bar = el("div", {class: "dp-groups", role: "group", "aria-label": "Show questions"});
    var show = function (key) {
      listed.forEach(function (x) { x.node.hidden = !(key === "all" || x.group === key); });
      [].forEach.call(bar.children, function (b) { b.setAttribute("aria-pressed", String(b.getAttribute("data-key") === key)); });
    };
    GROUPS.forEach(function (g) {
      var b = el("button", {type: "button", class: "btn sm", "data-key": g[0]}, g[1] + " (" + mine(g[0]).length + ")");
      b.addEventListener("click", function () { show(g[0]); });
      bar.append(b);
    });
    show(listed[0].group);

    var facts = [["Location", j.location], ["Posted", String(j.posted_at || "").slice(0, 10)], ["Salary", j.salary]].filter(function (f) { return f[1]; });
    return el("div", {class: "dp-qs"},
      el("p", {class: "dp-intro"}, "Simulated match: " + j.title + " at " + j.company + ". In the toolkit, you ask for one job's form and it picks the best match on the company's board; nothing is asked of any board here."),
      el("section", {class: "dp-match", "aria-label": "The posting matched"},
        el("p", {}, el("strong", {}, "Compared with the job's card (simulated)")),
        el("ul", {}, facts.map(function (f) { return el("li", {}, el("span", {"aria-hidden": "true"}, "✓ "), el("strong", {}, f[0] + " "), f[1]); }))),
      el("section", {class: "dp-questions", "aria-label": "Application questions"},
        el("h3", {}, "Application questions"),
        el("p", {class: "dp-intro"}, "Questions read from the company's application form and matched to your answer bank" + (j.profile ? " (answers from the " + j.profile + " profile where it has its own)" : "") + ". You review every answer and submit the form yourself; the toolkit never submits."),
        bar, listed.map(function (x) { return x.node; })));
  }

  function card(title) {
    var kids = Array.prototype.slice.call(arguments, 1);
    return el("section", {class: "dp-card"}, title ? el("h3", {}, title) : null, kids);
  }
  // the score as a ring that fills while the number counts up, as the local server draws it
  function scoreRing(score) {
    var n = Math.max(0, Math.min(100, Math.round(score))), ns = "http://www.w3.org/2000/svg";
    var svg = document.createElementNS(ns, "svg");
    svg.setAttribute("viewBox", "0 0 120 120");
    ["dp-track", "dp-arc"].forEach(function (cls) {
      var c = document.createElementNS(ns, "circle");
      [["cx", 60], ["cy", 60], ["r", 50], ["class", cls]].forEach(function (a) { c.setAttribute(a[0], a[1]); });
      svg.append(c);
    });
    svg.lastChild.style.strokeDashoffset = String(314 * (1 - n / 100));
    var count = el("div", {class: "dp-ring-n"});
    count.style.setProperty("--dp-count", String(n));
    var level = n >= 70 ? "high" : n >= 40 ? "mid" : "low";
    return el("div", {class: "dp-ring " + level, "aria-hidden": "true"}, svg, el("div", {class: "dp-ring-in"}, count, el("small", {}, "fit score")));
  }

  function fitTab(j) {
    var why = (j.score_why || []).slice(0, 8), mine = j.my_skills || [], lacking = j.lacking_skills || [];
    var chips = function (a, cls) { return a.length ? el("p", {class: "dp-chips"}, a.map(function (s) { return el("span", {class: "dp-chip " + cls}, s); })) : el("p", {}, "None."); };
    var facts = [["Workplace", j.workplace], ["Location", j.location], ["Pay", j.salary || "Not listed"]].filter(function (f) { return f[1]; });
    var named = mine.length + lacking.length;
    return el("div", {class: "dp-fit"},
      el("div", {class: "dp-score"},
        j.score != null ? scoreRing(j.score) : null,
        el("div", {}, el("h3", {}, "Why it was recommended" + (j.score != null ? " (score " + j.score + ")" : "")),
          el("p", {}, named ? "You have " + mine.length + " of the " + named + " skills this posting names." : "The posting names no skills the scorer tracks."))),
      card("Reasons", why.length ? el("ul", {class: "dp-reasons"}, why.map(function (t) { return el("li", {}, t); })) : el("p", {}, "No scoring notes on this card.")),
      card("Check before applying", el("dl", {class: "dp-facts"}, facts.map(function (f) { return [el("dt", {}, f[0]), el("dd", {}, f[1])]; }))),
      card("Your stack in this posting", chips(mine, "have")),
      card("In the posting, not on your resume", chips(lacking, "lack")));
  }

  // The user's resume as it is on the disk now (the Answers page can change it); the story bank comes with the persona file.
  function currentPersona() {
    var text = demo.answers && demo.files && demo.files.read ? demo.files.read(demo.answers.BASE.resume) : null;
    if (text) {
      var parsed = demo.answers.parseResume(text);
      if (parsed.name && parsed.roles.length) return Object.assign({}, persona, parsed);
    }
    return persona;
  }

  // ---- the dialog
  function head(title, tourBtn) {
    var x = el("button", {type: "button", class: "x", "aria-label": "Close"}, "✕");
    x.addEventListener("click", function () { dlg.close(); });
    return el("div", {class: "dlg-head"}, el("h2", {id: "demo-prep-h"}, title), tourBtn || null, x);
  }
  function foot() {
    var parts = Array.prototype.slice.call(arguments);
    var done = el("button", {type: "button", class: "btn primary"}, "Done");
    done.addEventListener("click", function () { dlg.close(); });
    return el("div", {class: "dlg-foot"}, parts, el("span", {class: "spacer"}), done);
  }

  function prepareSteps(select) {
    var pick = function (i) { return function () { select(i); }; };
    return [
      {sel: ".dp-tabs", title: "Four documents", text: "Prepare produces four things for one job: how well it fits, the application's questions answered, a tailored resume, and a cover letter."},
      {sel: "#dp-panel", title: "Fit", text: "Why this job was recommended, which of your skills it names, and which it names that you don't have. Check the workplace and pay before you invest time.", before: pick(0)},
      {sel: "#dp-panel .dp-q .dp-tag", title: "Questions", text: "Every answer says where it came from: your answer bank, a draft for you to review, or you. Demographic questions are never filled, and nothing is ever submitted for you.", before: pick(1)},
      {sel: "#dp-panel .dp-view", title: "The resume", text: "A one-page resume tailored to this posting, from your base resume. Bullets that cover more of the posting move up (↑) and the skills it names come first (highlighted).", before: pick(2)},
      {sel: "#dp-panel .dp-gap", title: "Never untrue", text: "Skills the posting asks for that your base resume doesn't have are left out and listed here, rather than stretched. Only facts already on your resume are ever used.", before: pick(2)},
      {sel: "#dp-panel .dp-checks", title: "Checks", text: "The toolkit checks the length (one page), the structure, the wording and the verbs before you see it. Anything over budget is cut first.", before: pick(2)},
      {sel: "#dp-panel .dp-view", title: "The cover letter", text: "Written from a template: introduce, connect the team's need to your work, three stories with results from your story bank, a short close.", before: pick(3)},
      {sel: "#dp-panel .dp-actions", title: "Download", text: "Download either document as plain text in the toolkit's own format, or save it as a PDF. In the real toolkit they are also rendered to a one-page PDF and a Word copy.", before: pick(3)}
    ];
  }

  function showResult(d, j, p) {
    var tabs = [["Fit", fitTab], ["Questions", questionsTab], ["Resume", resumeTab], ["Cover letter", coverTab]];
    var list = el("div", {role: "tablist", class: "dp-tabs", "aria-label": "Prepared documents"});
    var panel = el("div", {role: "tabpanel", class: "dp-panel", id: "dp-panel", tabindex: "0"});
    var buttons = tabs.map(function (t, i) {
      var b = el("button", {type: "button", role: "tab", id: "dp-tab-" + i, "aria-controls": "dp-panel", "aria-selected": "false", tabindex: "-1"}, t[0]);
      b.addEventListener("click", function () { select(i); });
      b.addEventListener("keydown", function (e) {
        var n = e.key === "ArrowRight" ? i + 1 : e.key === "ArrowLeft" ? i - 1 : e.key === "Home" ? 0 : e.key === "End" ? tabs.length - 1 : null;
        if (n == null) return;
        e.preventDefault(); select((n + tabs.length) % tabs.length); buttons[(n + tabs.length) % tabs.length].focus();
      });
      list.append(b);
      return b;
    });
    function select(i) {
      buttons.forEach(function (b, k) { b.setAttribute("aria-selected", String(k === i)); b.tabIndex = k === i ? 0 : -1; });
      panel.setAttribute("aria-labelledby", "dp-tab-" + i);
      panel.replaceChildren(tabs[i][1](j, p));
    }
    var tourBtn = el("button", {type: "button", class: "demo-tour", id: "dp-tour"}, "Tour this");
    tourBtn.addEventListener("click", function () {
      demo.startTour(prepareSteps(select), {host: d, onEnd: function () { tourBtn.focus(); }});
    });
    d.replaceChildren(head("Prepared: " + j.title + " at " + j.company, tourBtn),
      el("div", {class: "dlg-body"},
        el("p", {class: "dp-sample"}, "Sample output, simulated in the demo, for a made-up user. The real toolkit does this on your own machine from your own resume and answer bank."),
        list, panel),
      foot());
    select(0);
  }

  function prepare(j) {
    if (demo.flag) { demo.flag("prepared"); demo.activity.add("Opened Prepare for " + j.title + " at " + j.company); }
    var d = dialog(), status = el("p", {role: "status", "aria-live": "polite"}, STEPS[0]);
    d.replaceChildren(head("Prepare: " + j.title + " at " + j.company),
      el("div", {class: "dlg-body"}, status, el("progress", {max: String(STEPS.length), value: "0", "aria-label": "Progress"})),
      foot());
    d.showModal();
    var stepMs = (demo && demo.stepMs) || 650, i = 0, bar = d.querySelector("progress");
    var loaded = Promise.all([
      persona ? Promise.resolve() : loadScript("data/persona.js").then(function () { persona = window.DEMO_PERSONA; }),
      demo.files && demo.files.ready ? demo.files.ready() : Promise.resolve()
    ]);
    (function next() {
      if (!d.open) return;
      bar.value = i;
      if (i < STEPS.length) { status.textContent = STEPS[i++]; setTimeout(next, stepMs); return; }
      loaded.then(function () { if (d.open) showResult(d, j, currentPersona()); })
        .catch(function () { status.textContent = "The sample resume could not be loaded."; });
    })();
    return Promise.resolve();
  }

  Object.assign(demo, {
    prepare: prepare,
    buildDocuments: buildDocuments,
    tip: "Prepare application (p)\nShows what the toolkit prepares for a job: the application questions, a tailored resume and a cover letter.\nSimulated in the demo."
  });
})();
