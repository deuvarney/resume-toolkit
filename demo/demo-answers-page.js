// The Answers page (answers.html): the answer bank per profile, the question queue, the base documents and an import.
// Everything is read from and written to the toolkit's own files on the pretend disk through demo-answers.js, so an
// answer edited here is the one Prepare uses. Text is only ever put in with textContent, never as HTML.
(function () {
  "use strict";
  var demo = window.JOBWATCH_DEMO;
  if (!demo) return;
  // this script comes before demo.js in the page, so the helper is looked up when it is used, not at load
  var el = function () { return demo.el.apply(null, arguments); };
  var A = null;                       // demo.answers, once the scripts are all loaded
  var S = {profile: "shared", tab: "bank", q: "", status: "all", override: {}, docEdit: {}, skipped: [], imported: null, runs: null};
  var TABS = [["bank", "Answer bank"], ["queue", "Question queue"], ["documents", "Base documents"], ["import", "Import"]];
  var $ = function (id) { return document.getElementById(id); };
  var plural = function (n, w) { return n + " " + w + (n === 1 ? "" : "s"); };

  // ---- small helpers
  var toastTimer = null;
  function toast(msg) {
    var t = $("ans-toast");
    t.textContent = msg; t.classList.add("show");
    clearTimeout(toastTimer); toastTimer = setTimeout(function () { t.classList.remove("show"); }, 3500);
  }
  // a toast for something that was done is also kept in the "Done recently" list
  function done(msg) { toast(msg); if (demo.activity) demo.activity.add(msg); }
  function download(name, text) {
    var url = URL.createObjectURL(new Blob([text], {type: "text/plain;charset=utf-8"}));
    var a = el("a", {href: url, download: name});
    document.body.append(a); a.click(); a.remove();
    setTimeout(function () { URL.revokeObjectURL(url); }, 1500);
  }
  var lsGet = function (k, d) { try { var v = localStorage.getItem(k); return v == null ? d : JSON.parse(v); } catch (e) { return d; } };
  var lsSet = function (k, v) { try { localStorage.setItem(k, JSON.stringify(v)); } catch (e) { /* kept for this visit */ } };
  var profileLabel = function (key) {
    if (key === "shared") return "every profile";
    var run = S.runs && S.runs.runs[key];
    return run ? run.label : key;
  };
  var rows = function (text) { return Math.max(2, Math.min(14, String(text).split("\n").length + 1)); };
  var fills = function (text) { return (String(text).match(/<[^>]+>/g) || []).filter(function (x, i, all) { return all.indexOf(x) === i; }); };
  var shortPath = function (p) { return p.replace(/^reference\//, ""); };

  // ---- the tab bar, the profile menu and the page
  function renderBar() {
    var sel = $("ans-profile");
    sel.replaceChildren(el("option", {value: "shared"}, "Shared (every profile)"));
    if (S.runs) S.runs.order.filter(function (k) { return k !== "all"; }).forEach(function (k) {
      sel.append(el("option", {value: k}, S.runs.runs[k].label + " (" + k + ")"));
    });
    sel.value = S.profile;
    var queued = A.queue().filter(function (r) { return S.skipped.indexOf(r.type) < 0; }).length;
    var counts = {bank: A.load(S.profile).length, queue: queued};
    $("ans-tabs").replaceChildren.apply($("ans-tabs"), TABS.map(function (t, i) {
      var b = el("button", {type: "button", role: "tab", id: "ans-tab-" + t[0], "aria-selected": String(S.tab === t[0]), "aria-controls": "ans-main", tabindex: S.tab === t[0] ? "0" : "-1", "data-tab": t[0]},
        t[1], counts[t[0]] != null ? el("span", {class: "n"}, "(" + counts[t[0]] + ")") : null);
      b.addEventListener("click", function () { go(t[0]); });
      b.addEventListener("keydown", function (e) {
        var n = e.key === "ArrowRight" ? i + 1 : e.key === "ArrowLeft" ? i - 1 : null;
        if (n == null) return;
        e.preventDefault(); n = (n + TABS.length) % TABS.length; go(TABS[n][0]); $("ans-tab-" + TABS[n][0]).focus();
      });
      return b;
    }));
  }
  function go(tab) {
    S.tab = tab;
    try { history.replaceState(null, "", "#" + tab); } catch (e) { /* file page without history */ }
    render();
  }
  function render() {
    renderBar();
    var main = $("ans-main");
    main.setAttribute("role", "tabpanel"); main.setAttribute("aria-labelledby", "ans-tab-" + S.tab);
    main.replaceChildren(S.tab === "queue" ? queuePanel() : S.tab === "documents" ? documentsPanel() : S.tab === "import" ? importPanel() : bankPanel());
  }
  var rerender = render;

  // ---- the answer bank
  function bankPanel() {
    var items = A.load(S.profile), notes = A.fileNotes(), q = S.q.trim().toLowerCase();
    var statusOf = function (it) { return (A.getField(it.entry, "Status") || "draft").toLowerCase(); };
    var statuses = ["all"].concat(items.map(statusOf).filter(function (s, i, a) { return a.indexOf(s) === i; }));
    var shown = items.filter(function (it) {
      return (S.status === "all" || statusOf(it) === S.status) && (!q || (it.title + " " + A.answerOf(it.entry) + " " + A.getField(it.entry, "Seen as")).toLowerCase().indexOf(q) >= 0);
    });
    var intro = S.profile === "shared"
      ? "These are the answers Prepare starts from. Edit one and it is saved to its file; every profile uses it unless that profile has its own."
      : "Showing the answers for " + profileLabel(S.profile) + ". A shared answer can be overridden for this profile only (the shared one stays as it is); an override can be dropped to go back to the shared answer.";
    var groups = [], byFile = {};
    shown.forEach(function (it) { if (!byFile[it.file]) { byFile[it.file] = []; groups.push(it.file); } byFile[it.file].push(it); });
    var search = el("input", {type: "search", id: "ans-q", placeholder: "Search answers", "aria-label": "Search answers", value: S.q});
    search.addEventListener("input", function (e) { S.q = e.target.value; var pos = e.target.selectionStart; render(); var n = $("ans-q"); n.focus(); n.setSelectionRange(pos, pos); });
    return el("div", {class: "ans-panel"},
      el("p", {class: "ans-intro"}, intro),
      el("div", {class: "ans-tools"}, search,
        el("div", {class: "ans-chips", role: "group", "aria-label": "Status"}, statuses.map(function (s) {
          var b = el("button", {type: "button", "aria-pressed": String(S.status === s), "data-status": s}, s === "all" ? "All (" + items.length + ")" : s);
          b.addEventListener("click", function () { S.status = s; render(); });
          return b;
        })),
        newAnswerForm(items)),
      groups.length ? groups.map(function (file) {
        return el("section", {class: "ans-group"},
          el("h2", {}, el("code", {}, shortPath(file)), notes[file.split("/").pop()] ? el("span", {class: "ans-note"}, notes[file.split("/").pop()]) : null),
          byFile[file].map(entryCard));
      }) : el("p", {class: "ans-empty"}, "No answers match."));
  }

  function entryCard(item) {
    var e = item.entry, answer = A.answerOf(e), status = (A.getField(e, "Status") || "draft").toLowerCase();
    var key = item.file + "::" + item.title;
    var editable = S.profile === "shared" || item.source === "profile" || !!S.override[key];
    var text = el("textarea", {class: "ans-text", rows: String(rows(answer)), "aria-label": "Answer: " + item.title, spellcheck: "true"});
    text.value = answer;
    if (!editable) text.setAttribute("readonly", "");
    var statusSel = el("select", {"aria-label": "Status of " + item.title, disabled: editable ? null : ""},
      ["draft", "approved", "used"].map(function (s) { return el("option", {value: s}, s); }));
    statusSel.value = status;
    var save = el("button", {type: "button", class: "btn primary sm", disabled: ""}, S.profile !== "shared" && item.source === "shared" ? "Save for " + profileLabel(S.profile) : "Save");
    var revert = el("button", {type: "button", class: "btn sm", disabled: ""}, "Revert");
    var dirty = function () { save.disabled = revert.disabled = !(text.value !== answer || statusSel.value !== status); };
    text.addEventListener("input", function () { dirty(); text.rows = rows(text.value); });
    statusSel.addEventListener("change", dirty);
    revert.addEventListener("click", function () { text.value = answer; statusSel.value = status; text.rows = rows(answer); dirty(); });
    save.addEventListener("click", function () {
      var file = A.save(S.profile, item, {answer: text.value, status: statusSel.value});
      delete S.override[key];
      done("Saved to " + shortPath(file));
      rerender();
    });
    var badge = item.source === "profile"
      ? el("span", {class: "ans-badge profile"}, item.overrides ? "Replaces the shared answer" : "This profile only")
      : el("span", {class: "ans-badge"}, "Shared");
    var actions = [];
    if (editable) actions.push(save, revert);
    else {
      var over = el("button", {type: "button", class: "btn sm", "data-override": item.title}, "Override for " + profileLabel(S.profile));
      over.addEventListener("click", function () { S.override[key] = true; rerender(); var t = document.querySelector('[aria-label="Answer: ' + item.title.replace(/"/g, '\\"') + '"]'); if (t) t.focus(); });
      actions.push(over);
    }
    if (item.source === "profile" && item.overrides) {
      var reset = el("button", {type: "button", class: "btn quiet sm", "data-reset": item.title}, "Use the shared answer");
      reset.addEventListener("click", function () { A.resetOverride(S.profile, item); done("Back to the shared answer"); rerender(); });
      actions.push(reset);
    }
    var seen = A.seenAs(e), used = A.getField(e, "Used"), parts = fills(answer);
    return el("article", {class: "ans-card", "data-title": item.title},
      el("div", {class: "ans-head"}, el("h3", {}, item.title), badge, editable ? statusSel : el("span", {class: "ans-status " + status}, status)),
      seen.length ? el("p", {class: "ans-seen"}, el("span", {}, "Seen as"), seen.map(function (s) { return el("q", {}, s); })) : null,
      text,
      parts.length ? el("p", {class: "ans-fill"}, "Parts to fill in for each job: ", parts.map(function (x) { return el("code", {}, x); })) : null,
      used ? el("p", {class: "ans-used"}, "Used: " + used) : null,
      el("div", {class: "ans-actions"}, actions));
  }

  function newAnswerForm(items) {
    var files = A.answerFiles(), where = el("select", {id: "ans-new-file", "aria-label": "Where to keep it"},
      files.map(function (f) { return el("option", {value: f}, "Shared: " + shortPath(f)); }));
    if (S.profile !== "shared") where.append(el("option", {value: "profile"}, "This profile only (" + profileLabel(S.profile) + ")"));
    var title = el("input", {type: "text", id: "ans-new-title", placeholder: "Short label, e.g. Start date", "aria-label": "Label"});
    var seen = el("input", {type: "text", id: "ans-new-seen", placeholder: 'The wording it appears as, e.g. "When can you start?"', "aria-label": "Wording"});
    var status = el("select", {id: "ans-new-status", "aria-label": "Status"}, ["draft", "approved"].map(function (s) { return el("option", {value: s}, s); }));
    var text = el("textarea", {id: "ans-new-text", rows: "3", placeholder: "The answer", "aria-label": "Answer"});
    var add = el("button", {type: "button", class: "btn primary sm", id: "ans-new-add"}, "Add answer");
    add.addEventListener("click", function () {
      if (!title.value.trim()) { toast("Give it a short label first"); title.focus(); return; }
      if (items.some(function (it) { return it.title.toLowerCase() === title.value.trim().toLowerCase(); })) { toast("There is already an answer called that"); return; }
      var file = where.value === "profile" ? A.profileFile(S.profile) : where.value;
      A.addEntry(file, {title: title.value.trim(), seen: seen.value.trim(), status: status.value, answer: text.value});
      done("Added to " + shortPath(file));
      rerender();
    });
    return el("details", {class: "ans-new"}, el("summary", {class: "btn sm"}, "New answer"),
      el("div", {class: "ans-newbody"},
        el("label", {}, el("span", {}, "Where"), where), el("label", {}, el("span", {}, "Label"), title), el("label", {}, el("span", {}, "Wording"), seen),
        el("label", {}, el("span", {}, "Status"), status), el("label", {class: "wide"}, el("span", {}, "Answer"), text), add));
  }

  // ---- the question queue
  function queuePanel() {
    var all = A.queue(), skipped = all.filter(function (r) { return S.skipped.indexOf(r.type) >= 0; });
    var open = all.filter(function (r) { return S.skipped.indexOf(r.type) < 0; });
    var cards = open.map(queueCard);
    return el("div", {class: "ans-panel"},
      el("p", {class: "ans-intro"}, "Questions that come up on forms but need your own answer, once. Answer one and it moves into the answer bank (and out of this list); skip what you'd rather not answer yet. Demographic and legal questions are never queued: you answer those on the form."),
      cards.length ? cards : el("p", {class: "ans-empty"}, all.length ? "Everything left is skipped." : "Nothing is waiting. New questions found on application forms appear here."),
      skipped.length ? el("details", {class: "ans-skipped"}, el("summary", {}, "Skipped for now (" + skipped.length + ")"),
        skipped.map(function (r) {
          var b = el("button", {type: "button", class: "btn sm", "data-unskip": r.type}, "Put back");
          b.addEventListener("click", function () { S.skipped = S.skipped.filter(function (t) { return t !== r.type; }); lsSet("jobwatch.answers.skipped", S.skipped); rerender(); });
          return el("p", {}, el("strong", {}, r.type), " ", b);
        })) : null);
  }
  function queueCard(row) {
    var text = el("textarea", {class: "ans-text", rows: "3", "aria-label": "Your answer to " + row.type, placeholder: row.needs});
    var dest = el("select", {"aria-label": "Where to keep it"}, [el("option", {value: "shared"}, "Shared facts (every profile)")]);
    if (S.profile !== "shared") dest.append(el("option", {value: "profile"}, "This profile only (" + profileLabel(S.profile) + ")"));
    var add = el("button", {type: "button", class: "btn primary sm", "data-add": row.type}, "Add to the answer bank");
    var skip = el("button", {type: "button", class: "btn sm", "data-skip": row.type}, "Skip for now");
    add.addEventListener("click", function () {
      if (!text.value.trim()) { toast("Write the answer first, or skip it"); text.focus(); return; }
      var file = A.answerQueued(row, {dest: dest.value, profile: S.profile, answer: text.value});
      done("Added to " + shortPath(file) + ", approved");
      rerender();
    });
    skip.addEventListener("click", function () { S.skipped.push(row.type); lsSet("jobwatch.answers.skipped", S.skipped); rerender(); });
    return el("article", {class: "ans-card", "data-queued": row.type},
      el("div", {class: "ans-head"}, el("h3", {}, row.type), el("span", {class: "ans-badge queue"}, "Waiting")),
      el("p", {class: "ans-seen"}, el("span", {}, "Typical wording"), el("q", {}, row.wording.replace(/^"|"$/g, ""))),
      el("p", {class: "ans-needs"}, el("strong", {}, "Needs from you: "), row.needs),
      text, el("div", {class: "ans-actions"}, dest, add, skip));
  }

  // ---- the base documents, shown as documents
  var todayStamp = function () { var d = new Date(); return d.getFullYear() + ("0" + (d.getMonth() + 1)).slice(-2) + ("0" + d.getDate()).slice(-2); };
  var fillParts = function (text) {
    return String(text).split(/(<[^>]+>)/).map(function (part) { return /^<[^>]+>$/.test(part) ? el("span", {class: "dp-fill", title: "Filled in for each job"}, part) : part; });
  };
  // the resume, laid out like the one-page resume the toolkit renders
  function resumePaper(text) {
    var r = A.parseResume(text);
    if (!r.name && !r.roles.length) return el("div", {class: "dp-paper"}, el("p", {}, "Nothing to show yet. Start with: Your Name | Your Title"));
    var sect = function (n) { return el("h4", {class: "dp-sect"}, n); };
    return el("div", {class: "dp-paper", role: "document", "aria-label": "Resume preview"},
      el("div", {class: "dp-head"}, el("strong", {}, r.name || "Your name"), el("span", {}, r.role)),
      el("div", {class: "dp-contact"}, r.contact),
      r.summary ? [sect("Summary"), el("p", {}, r.summary)] : null,
      r.roles.length ? [sect("Experience"), r.roles.map(function (role) {
        return el("div", {class: "dp-role"}, el("div", {class: "dp-rhead"}, role.head), el("div", {class: "dp-dates"}, role.dates),
          el("ul", {}, role.bullets.map(function (b) { return el("li", {}, b); })));
      })] : null,
      r.skills.length ? [sect("Skills"), el("ul", {class: "dp-skills"}, r.skills.map(function (s) { return el("li", {}, el("strong", {}, s.category + ": "), s.items.join(" | ")); }))] : null,
      r.education.length ? [sect("Education"), r.education.map(function (e) { return el("p", {}, e); })] : null);
  }
  // the cover letter: blocks separated by blank lines, "* " lines as a list, <parts> that are filled in for each job
  function letterPaper(text) {
    var blocks = String(text || "").trim().split(/\n\s*\n/).filter(Boolean);
    return el("div", {class: "dp-paper dp-letter", role: "document", "aria-label": "Cover letter preview"}, blocks.map(function (b, i) {
      var lines = b.split("\n");
      if (lines.every(function (l) { return /^\*\s/.test(l); })) return el("ul", {}, lines.map(function (l) { return el("li", {}, fillParts(l.replace(/^\*\s+/, ""))); }));
      var out = [];
      lines.forEach(function (l, k) { if (k) out.push(el("br")); out.push(i === 0 && k === 0 ? el("strong", {}, l) : fillParts(l)); });
      return el("p", {}, out);
    }));
  }
  // a small markdown renderer for the exported skills file: headings, lists, tables, code, bold, italics, links
  function inline(text) {
    var out = [], rx = /(\*\*[^*]+\*\*|`[^`]+`|\[[^\]]+\]\(https?:\/\/[^)\s]+\)|_[^_]+_)/g, last = 0, m;
    while ((m = rx.exec(text))) {
      if (m.index > last) out.push(text.slice(last, m.index));
      var tok = m[0];
      if (tok[0] === "*") out.push(el("strong", {}, tok.slice(2, -2)));
      else if (tok[0] === "`") out.push(el("code", {}, tok.slice(1, -1)));
      else if (tok[0] === "_") out.push(el("em", {class: "muted"}, tok.slice(1, -1)));
      else { var l = /^\[([^\]]+)\]\((.+)\)$/.exec(tok); out.push(el("a", {href: l[2], target: "_blank", rel: "noopener"}, l[1])); }
      last = m.index + tok.length;
    }
    if (last < text.length) out.push(text.slice(last));
    return out;
  }
  function markdown(text) {
    var lines = String(text).split("\n"), out = [], i = 0;
    while (i < lines.length) {
      var l = lines[i], m;
      if (/^```/.test(l)) {
        var code = []; i++;
        while (i < lines.length && !/^```/.test(lines[i])) code.push(lines[i++]);
        i++; out.push(el("pre", {}, el("code", {}, code.join("\n")))); continue;
      }
      if ((m = /^(#{1,3})\s+(.*)$/.exec(l))) { out.push(el("h" + m[1].length, {}, inline(m[2]))); i++; continue; }
      if (/^\|/.test(l) && i + 1 < lines.length && /^\|[\s|:-]+\|?\s*$/.test(lines[i + 1])) {
        var cells = function (row) { return row.replace(/^\||\|\s*$/g, "").split("|").map(function (c) { return c.trim(); }); };
        var head = cells(l), body = []; i += 2;
        while (i < lines.length && /^\|/.test(lines[i])) body.push(cells(lines[i++]));
        out.push(el("table", {}, el("thead", {}, el("tr", {}, head.map(function (c) { return el("th", {}, inline(c)); }))),
          el("tbody", {}, body.map(function (r) { return el("tr", {}, r.map(function (c) { return el("td", {}, inline(c)); })); }))));
        continue;
      }
      if (/^[-*]\s+/.test(l) || /^\d+\.\s+/.test(l)) {
        var ordered = /^\d+\./.test(l), items = [];
        while (i < lines.length && (ordered ? /^\d+\.\s+/ : /^[-*]\s+/).test(lines[i])) items.push(lines[i++].replace(ordered ? /^\d+\.\s+/ : /^[-*]\s+/, ""));
        out.push(el(ordered ? "ol" : "ul", {}, items.map(function (x) { return el("li", {}, inline(x)); }))); continue;
      }
      if (!l.trim()) { i++; continue; }
      var para = [];
      while (i < lines.length && lines[i].trim() && !/^(#{1,3}\s|```|\||[-*]\s|\d+\.\s)/.test(lines[i])) para.push(lines[i++]);
      out.push(el("p", {}, inline(para.join(" "))));
    }
    return out;
  }
  function meter(kind, text) {
    if (kind === "resume") {
      var n = text.length;
      return {note: n.toLocaleString() + " characters" + (n > 3650 ? " (over the 3,650 one-page budget)" : " of the 3,650 one-page budget"), pct: Math.min(100, Math.round(n / 36.5)), over: n > 3650};
    }
    var w = text.trim() ? text.trim().split(/\s+/).length : 0;
    return {note: w + " words as a template; each letter written from it aims for 280 to 340", pct: Math.min(100, Math.round(w / 3.4)), over: false};
  }
  function meterNode(kind, text) {
    var m = meter(kind, text);
    return el("div", {class: "ans-meter" + (m.over ? " over" : "")}, el("span", {class: "bar", "aria-hidden": "true"}, el("span", {style: "width:" + m.pct + "%"})), el("span", {class: "ans-note"}, m.note));
  }

  function documentsPanel() {
    var d = A.docs();
    return el("div", {class: "ans-panel"},
      el("p", {class: "ans-intro"}, "The files Prepare tailors from. Edit them here, with a live preview (a dated copy is kept), and the next Prepare uses the new text. Download them to keep a copy or start another home folder."),
      docCard("Base resume", A.BASE.resume, d.resume, "resume"),
      docCard("Base cover letter", A.BASE.letter, d.letter, "letter"),
      infoCard(), allCard());
  }
  function docCard(title, path, text, kind) {
    var name = path.split("/").pop(), editing = !!S.docEdit[path], paper = kind === "resume" ? resumePaper : letterPaper;
    var current = text || "";
    var head = el("div", {class: "ans-head"}, el("h3", {}, title), el("code", {}, path), editing ? el("span", {class: "ans-badge editing"}, "Editing") : null);
    if (!editing) {
      var dl = el("button", {type: "button", class: "btn sm", "data-download": name}, "Download .txt");
      dl.addEventListener("click", function () { download(name, current); done("Downloaded " + name); });
      var edit = el("button", {type: "button", class: "btn sm", "data-edit": name}, "Edit");
      edit.addEventListener("click", function () { S.docEdit[path] = true; rerender(); });
      return el("article", {class: "ans-card ans-docs", "data-doc": name}, head,
        el("div", {class: "ans-view", tabindex: "0", "aria-label": title + " preview"}, paper(current)), meterNode(kind, current),
        el("div", {class: "ans-actions"}, edit, dl));
    }
    var box = el("textarea", {class: "ans-doc ans-text", id: "doc-" + name, "aria-label": title + " text", spellcheck: "false"});
    box.value = current;
    var live = el("div", {class: "ans-view compact", "aria-live": "off"}, paper(current)), gauge = el("div", {}, meterNode(kind, current)), dirty = el("span", {class: "ans-dirty"});
    var refresh = function () {
      live.replaceChildren(paper(box.value)); gauge.replaceChildren(meterNode(kind, box.value));
      dirty.textContent = box.value !== current ? "Unsaved changes" : "";
    };
    box.addEventListener("input", refresh);
    var save = el("button", {type: "button", class: "btn primary sm", "data-save": name}, "Save");
    save.addEventListener("click", function () {
      if (box.value !== current) {
        demo.files.write(path + ".bak-" + todayStamp(), current);   // a dated copy first, as for any file the pages change
        demo.files.write(path, box.value.replace(/\s+$/, "") + "\n");
        done("Saved " + name + " (a dated copy was kept)");
      }
      delete S.docEdit[path]; rerender();
    });
    var revert = el("button", {type: "button", class: "btn sm"}, "Revert");
    revert.addEventListener("click", function () { box.value = current; refresh(); });
    var cancel = el("button", {type: "button", class: "btn quiet sm"}, "Cancel");
    cancel.addEventListener("click", function () { delete S.docEdit[path]; rerender(); });
    return el("article", {class: "ans-card ans-docs", "data-doc": name}, head,
      el("div", {class: "ans-edit"}, el("div", {}, el("h4", {}, "Text (the toolkit's format)"), box), el("div", {}, el("h4", {}, "Preview"), live)),
      gauge, el("div", {class: "ans-editbar"}, save, revert, cancel, dirty));
  }
  function infoCard() {
    var md = A.skillsAndInfo(S.profile), source = !!S.mdSource;
    var dl = el("button", {type: "button", class: "btn sm", "data-download": "skills-and-information.md"}, "Download .md");
    dl.addEventListener("click", function () { download("skills-and-information.md", md); done("Downloaded skills-and-information.md"); });
    var seg = el("div", {class: "ans-seg", role: "group", "aria-label": "How to show it"}, [["preview", "Preview"], ["source", "Markdown"]].map(function (v) {
      var b = el("button", {type: "button", "aria-pressed": String((v[0] === "source") === source), "data-md": v[0]}, v[1]);
      b.addEventListener("click", function () { S.mdSource = v[0] === "source"; rerender(); });
      return b;
    }));
    return el("article", {class: "ans-card ans-docs", "data-doc": "skills-and-information.md"},
      el("div", {class: "ans-head"}, el("h3", {}, "Skills and information"), el("span", {class: "ans-note"}, "Skills, confirmed skills, answers and facts in one readable file"), el("span", {style: "margin-left:auto"}, seg)),
      source ? el("pre", {class: "ans-doc", tabindex: "0", "aria-label": "Skills and information text"}, md) : el("div", {class: "ans-md", tabindex: "0", "aria-label": "Skills and information preview"}, markdown(md)),
      el("div", {class: "ans-actions"}, dl));
  }
  function allCard() {
    var dl = el("button", {type: "button", class: "btn primary sm", "data-download": "all"}, "Download everything (.txt)");
    dl.addEventListener("click", function () { download("toolkit-base-files.txt", A.everything(S.profile)); done("Downloaded toolkit-base-files.txt"); });
    return el("article", {class: "ans-card", "data-doc": "all"},
      el("div", {class: "ans-head"}, el("h3", {}, "Everything"), el("span", {class: "ans-note"}, "The resume, cover letter, skills and answers together")), el("div", {class: "ans-actions"}, dl));
  }

  // ---- import a resume (a prototype: the real one is an agent skill)
  function importPanel() {
    var paste = el("textarea", {class: "ans-text", id: "ans-import-text", rows: "10", placeholder: "Paste your resume's text here", "aria-label": "Resume text", spellcheck: "false"});
    paste.value = S.imported ? S.imported.text : "";
    var name = el("span", {class: "ans-filename"}, "No file chosen");
    var file = el("input", {type: "file", id: "ans-import-file", class: "ans-vh", accept: ".txt,.md,text/plain"});
    var choose = el("label", {class: "btn", for: "ans-import-file"}, "Choose a file…");
    var load = function (f) { if (f) f.text().then(function (txt) { paste.value = txt; name.textContent = f.name; }); };
    file.addEventListener("change", function () { load(file.files[0]); });
    var drop = el("div", {class: "ans-drop", id: "ans-drop"}, el("p", {class: "ans-drop-text"}, "Or drop a .txt or .md file here. PDF and Word are read by the agent skill, not this prototype."), file, choose, name);
    ["dragenter", "dragover"].forEach(function (ev) { drop.addEventListener(ev, function (e) { e.preventDefault(); drop.classList.add("over"); }); });
    ["dragleave", "drop"].forEach(function (ev) { drop.addEventListener(ev, function (e) { e.preventDefault(); drop.classList.remove("over"); }); });
    drop.addEventListener("drop", function (e) { load(e.dataTransfer && e.dataTransfer.files[0]); });
    var read = el("button", {type: "button", class: "btn primary", id: "ans-import-read"}, "Read it");
    read.addEventListener("click", function () {
      if (!paste.value.trim()) { toast("Paste some text first"); return; }
      S.imported = {text: paste.value, skills: A.extractSkills(paste.value), resume: A.parseResume(paste.value)};
      rerender();
    });
    return el("div", {class: "ans-panel"},
      el("p", {class: "ans-intro"}, "Start from a resume you already have. In the toolkit an agent skill reads your resume and cover letters (PDF, Word or text) and proposes the base files, asking before it writes anything. This prototype reads pasted text and shows what it would propose; nothing leaves this browser."),
      el("div", {class: "ans-card"}, paste, drop, el("div", {class: "ans-actions"}, read)),
      S.imported ? importResult() : null);
  }
  function importResult() {
    var im = S.imported, r = im.resume, found = im.skills.found, amb = im.skills.ambiguous;
    var inFormat = /^SUMMARY$/m.test(im.text) && /^EXPERIENCE$/m.test(im.text) && /^SKILLS$/m.test(im.text);
    var boxes = function (list, checked) {
      return list.map(function (s) {
        var cb = el("input", {type: "checkbox", value: s.name, checked: checked ? "" : null});
        return el("label", {class: "ans-pick"}, cb, s.name, el("span", {class: "ans-note"}, s.category));
      });
    };
    var foundBoxes = boxes(found, true), ambBoxes = boxes(amb, false);
    var addSkills = el("button", {type: "button", class: "btn primary sm", id: "ans-import-skills"}, "Add the ticked skills to confirmed skills");
    addSkills.addEventListener("click", function () {
      var names = [].concat(foundBoxes, ambBoxes).map(function (l) { return l.firstChild; }).filter(function (c) { return c.checked; }).map(function (c) { return c.value; });
      var n = A.addConfirmedSkills(names, "imported resume (" + new Date().toISOString().slice(0, 10) + ")");
      done(n ? "Added " + plural(n, "skill") + " to confirmed-skills.md" : "Those are already in confirmed-skills.md");
      rerender();
    });
    var replace = el("button", {type: "button", class: "btn sm", id: "ans-import-base", disabled: inFormat ? null : ""}, "Use this text as the base resume");
    replace.addEventListener("click", function () { A.replaceBaseResume(im.text); done("Base resume replaced (a dated copy of the old one was kept)"); rerender(); });
    return el("div", {class: "ans-card ans-result", id: "ans-import-result"},
      el("h3", {}, "What it found"),
      el("ul", {class: "ans-found"},
        el("li", {}, r.name ? "Name: " + r.name + (r.role ? ", " + r.role : "") : "No name on the first line."),
        el("li", {}, r.contact ? "Contact line: " + r.contact : "No contact line."),
        el("li", {}, inFormat ? "Sections: summary, experience (" + plural(r.roles.length, "role") + ", " + plural(r.roles.reduce(function (n, x) { return n + x.bullets.length; }, 0), "bullet") + "), skills (" + plural(r.skills.length, "line") + "), education."
          : "The text isn't in the toolkit's layout (SUMMARY, EXPERIENCE, SKILLS, EDUCATION). The agent skill would reformat it and ask about anything unclear; this prototype can still read the skills.")),
      el("h4", {}, "Skills named in it (" + found.length + ")"),
      found.length ? el("div", {class: "ans-picks"}, foundBoxes) : el("p", {class: "ans-empty"}, "No known technologies found."),
      amb.length ? [el("h4", {}, "Could mean something else (" + amb.length + ")"), el("p", {class: "ans-note"}, "Common words that are also names. Tick the ones you mean."), el("div", {class: "ans-picks"}, ambBoxes)] : null,
      el("p", {class: "ans-note"}, "Nothing is written until you press a button. Skills go to confirmed-skills.md with this resume as the source; they are never added to the resume itself."),
      el("div", {class: "ans-actions"}, addSkills, replace));
  }

  // ---- start
  function loadRuns() {
    return new Promise(function (ok) {
      var s = document.createElement("script");
      s.src = "data/runs.js";
      s.onload = s.onerror = function () { s.remove(); S.runs = window.DEMO_RUNS || null; ok(); };
      document.head.append(s);
    });
  }
  function start() {
    A = demo.answers;
    if (!A || !demo.files) return;
    S.skipped = lsGet("jobwatch.answers.skipped", []);
    var tab = location.hash.slice(1);
    if (TABS.some(function (t) { return t[0] === tab; })) S.tab = tab;
    $("ans-profile").addEventListener("change", function (e) { S.profile = e.target.value; S.override = {}; render(); });
    Promise.all([demo.files.ready(), loadRuns()]).then(render);
  }
  document.addEventListener("DOMContentLoaded", start);
  window.addEventListener("hashchange", function () {
    var tab = location.hash.slice(1);
    if (A && TABS.some(function (t) { return t[0] === tab; }) && tab !== S.tab) { S.tab = tab; render(); }
  });
})();
