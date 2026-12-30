// The toolkit's own form controls, used by the results pages, toolkit-server's pages and the demo: dropdowns, dialogs,
// switches, steppers, sliders, color picking, and inputs that hold removable values. window.RTKUI.
// Text from files is only ever put in with textContent or value.
(function () {
  "use strict";
  if (window.RTKUI) return;  // a page may include it and the server add it again
  var CSS = [
    "[data-rtk] [hidden],.rk-hidden{display:none !important}",
    "input[type=checkbox]{appearance:none;-webkit-appearance:none;width:18px;height:18px;margin:0;border:1.5px solid var(--line-strong);border-radius:5px;background:var(--card);display:inline-grid;place-content:center;cursor:pointer;flex:none}",
    "input[type=checkbox]:checked{background:var(--accent);border-color:var(--accent)}",
    "input[type=checkbox]:checked::after{content:'';width:5px;height:9px;border:solid var(--accent-ink);border-width:0 2px 2px 0;transform:translateY(-1px) rotate(45deg)}",
    ".rk-sel{position:relative;display:block}.rk-sel>select{display:none}",
    ".rk-sel.rk-inline{display:inline-block;vertical-align:middle;max-width:100%}.rk-inline .rk-btn{white-space:nowrap;font:inherit;font-size:var(--fs-small)}.rk-inline .rk-pop{width:max-content;max-width:22rem}",
    ".rk-btn:disabled{opacity:.55;cursor:default}.rk-pop{font-weight:400}",
    ".rk-btn{display:flex;align-items:center;justify-content:space-between;gap:10px;width:100%;min-height:var(--ctl-h);padding:4px 12px;text-align:left;border:1px solid var(--line-strong);border-radius:var(--r);background:var(--card);color:var(--ink);cursor:pointer}",
    ".rk-btn:hover,.rk-btn[aria-expanded=true]{border-color:var(--accent)}.rk-btn::after{content:'';width:7px;height:7px;border:solid var(--muted);border-width:0 2px 2px 0;transform:rotate(45deg) translateY(-2px);flex:none}",
    ".rk-pop{position:fixed;inset:auto;z-index:60;max-height:300px;overflow:auto;margin:0;padding:4px;list-style:none;background:var(--card);border:1px solid var(--line-strong);border-radius:var(--r);box-shadow:var(--shadow);min-width:200px;text-align:left}",
    ".rk-opt small{display:block;font-weight:400;font-size:var(--fs-xs);line-height:1.35;color:var(--muted);margin-top:1px}",
    ".rk-panel{border:1.5px solid color-mix(in srgb,var(--accent) 45%,var(--line));border-radius:16px;background:color-mix(in srgb,var(--accent-soft) 55%,var(--card));padding:var(--s4);display:flex;flex-direction:column;gap:var(--s3)}",
    ".rk-panel h3{margin:0;font-size:var(--fs-h3)}.rk-field{display:flex;flex-direction:column;gap:4px;min-width:0}",
    ".rk-field>span:not(.rk-sel){font-size:var(--fs-xs);font-weight:700;text-transform:uppercase;letter-spacing:.05em;color:var(--muted)}",
    ".rk-field .rk-btn{min-height:40px;border-radius:10px;font-weight:600;font-size:var(--fs-small)}",
    ".rk-hint{margin:0;font-size:var(--fs-xs);line-height:1.45;color:var(--muted)}",
    ".rk-group{padding:8px 10px 3px;font-size:var(--fs-xs);font-weight:700;text-transform:uppercase;letter-spacing:.05em;color:var(--muted)}",
    ".rk-opt{display:flex;justify-content:space-between;gap:10px;padding:7px 10px;border-radius:var(--r-sm);cursor:pointer}",
    ".rk-opt.active{background:var(--accent-soft)}.rk-opt[aria-selected=true]{font-weight:600}.rk-opt[aria-selected=true]::after{content:'✓';color:var(--accent)}",
    ".rk-chips{position:relative;display:flex;flex-wrap:wrap;gap:6px;align-items:center;padding:6px;border:1px solid var(--line-strong);border-radius:var(--r);background:var(--card)}",
    ".rk-chips:focus-within{border-color:var(--accent)}.rk-chip{display:inline-flex;align-items:center;gap:4px;padding:1px 4px 1px 10px;border-radius:999px;background:var(--accent-soft);font-size:var(--fs-small)}",
    ".rk-x{border:0;background:transparent;color:var(--muted);cursor:pointer;border-radius:50%;width:20px;height:20px;line-height:1;padding:0}.rk-x:hover{background:var(--bad-soft);color:var(--bad)}",
    ".rk-type{flex:1 1 120px;min-width:80px;border:0;background:transparent;color:var(--ink);padding:3px 4px;outline:0}",
    ".rk-text{width:100%;box-sizing:border-box;min-height:var(--ctl-h);padding:6px 12px;border:1px solid var(--line-strong);border-radius:var(--r);background:var(--card);color:var(--ink)}",
    ".rk-wrap{position:relative}",
    ".rk-step{display:inline-flex;align-items:stretch;border:1px solid var(--line-strong);border-radius:var(--r);overflow:hidden;background:var(--card)}",
    ".rk-step button{border:0;background:var(--raise);color:var(--ink);width:32px;cursor:pointer;font-size:17px}.rk-step button:hover{background:var(--accent-soft)}",
    ".rk-step input{width:68px;border:0;background:transparent;color:var(--ink);text-align:center;padding:6px 2px;-moz-appearance:textfield}.rk-step input::-webkit-inner-spin-button{-webkit-appearance:none}",
    ".rk-row{display:flex;flex-wrap:wrap;gap:8px;align-items:center}",
    ".rk-pos{display:flex;flex-direction:column;gap:2px;font-size:var(--fs-xs);color:var(--muted)}",
    ".rk-slide{display:flex;gap:10px;align-items:center}.rk-slide input{flex:1;accent-color:var(--accent)}.rk-slide output{min-width:8em;font-variant-numeric:tabular-nums;font-size:var(--fs-small)}",
    ".rk-switch{display:inline-flex;align-items:center;gap:8px;border:0;background:transparent;color:var(--ink);cursor:pointer;padding:2px 0}",
    ".rk-switch i{width:36px;height:20px;border-radius:999px;background:var(--line-strong);position:relative;flex:none;transition:background .15s}",
    ".rk-switch i::after{content:'';position:absolute;top:2px;left:2px;width:16px;height:16px;border-radius:50%;background:#fff;transition:left .15s}",
    ".rk-switch[aria-checked=true] i{background:var(--accent)}.rk-switch[aria-checked=true] i::after{left:18px}",
    ".rk-seg{display:inline-flex;flex-wrap:wrap;gap:2px;padding:3px;border:1px solid var(--line-strong);border-radius:var(--r);background:var(--raise)}",
    ".rk-seg button{border:0;background:transparent;color:var(--ink);padding:4px 11px;border-radius:var(--r-sm);cursor:pointer}.rk-seg button[aria-pressed=true]{background:var(--card);box-shadow:var(--shadow-sm);font-weight:600;outline:1.5px solid var(--accent)}",
    ".rk-swatch{width:26px;height:26px;border-radius:50%;border:2px solid var(--card);outline:1px solid var(--line-strong);cursor:pointer;padding:0}.rk-swatch[aria-pressed=true]{outline:2.5px solid var(--accent)}",
    ".rk-color{width:40px;height:32px;padding:0;border:1px solid var(--line-strong);border-radius:var(--r-sm);background:var(--card);cursor:pointer}",
    ".rk-ask p{margin:0 0 var(--s3)}.rk-ask .rk-foot{display:flex;justify-content:flex-end;gap:var(--s2);margin-top:var(--s4)}.rk-ask .rk-body{padding:var(--s4) var(--s5)}"
  ].join("\n");
  var style = document.createElement("style");
  style.textContent = CSS;
  document.head.append(style);

  var uid = 0;
  var nid = function () { return "rk" + (++uid); };
  function el(tag, attrs, kids) {
    var n = document.createElement(tag);
    Object.keys(attrs || {}).forEach(function (k) { n.setAttribute(k, attrs[k]); });
    [].concat(kids == null ? [] : kids).forEach(function (c) { n.append(c); });
    return n;
  }
  function btn(label, attrs, run) {
    var b = el("button", Object.assign({type: "button"}, attrs), label);
    b.addEventListener("click", run);
    return b;
  }

  // A popup list under `host`, driven by the keyboard from `owner`. items: [{value, label, group, selected}]
  function popup(host, owner, pick) {
    var list = el("ul", {"class": "rk-pop", role: "listbox", id: nid(), "aria-label": "Choices"}), active = -1, shown = [];
    list.hidden = true;
    // as a popover it is drawn over the page, outside anything that would clip or scroll it
    if (list.showPopover) list.setAttribute("popover", "manual");
    host.append(list);
    owner.setAttribute("aria-controls", list.id);
    owner.setAttribute("aria-expanded", "false");
    function mark(i) {
      var opts = list.querySelectorAll("[role=option]");
      active = opts.length ? (i + opts.length) % opts.length : -1;
      opts.forEach(function (o, n) { o.classList.toggle("active", n === active); });
      if (active >= 0) { owner.setAttribute("aria-activedescendant", opts[active].id); opts[active].scrollIntoView({block: "nearest"}); }
    }
    var inline = function () { return host.classList.contains("rk-inline"); };
    // under the control, or above it when there is more room there
    function place() {
      var r = host.getBoundingClientRect(), gap = 4, edge = 8;
      var below = window.innerHeight - r.bottom - gap - edge, above = r.top - gap - edge;
      list.style.minWidth = Math.max(r.width, inline() ? 0 : 200) + "px";
      list.style.width = inline() ? "" : list.style.minWidth;
      list.style.maxHeight = "300px";
      var up = list.offsetHeight > below && above > below;
      list.style.maxHeight = Math.max(80, Math.min(300, up ? above : below)) + "px";
      list.style.top = (up ? r.top - gap - list.offsetHeight : r.bottom + gap) + "px";
      list.style.left = Math.max(edge, Math.min(r.left, document.documentElement.clientWidth - list.offsetWidth - edge)) + "px";
    }
    // the list stays put on the screen, so it closes when what it belongs to moves
    function moved(e) { if (e.target !== list) close(); }
    function close() { window.removeEventListener("scroll", moved, true); window.removeEventListener("resize", moved);
      if (list.matches("[popover]") && list.matches(":popover-open")) list.hidePopover();
      list.hidden = true; owner.setAttribute("aria-expanded", "false"); owner.removeAttribute("aria-activedescendant"); }
    function open(items) {
      shown = items;
      list.replaceChildren();
      var group = "";
      items.forEach(function (it) {
        if (it.group && it.group !== group) { group = it.group; list.append(el("li", {"class": "rk-group", role: "presentation"}, group)); }
        var o = el("li", {"class": "rk-opt", role: "option", id: nid(), "aria-selected": String(!!it.selected)},
          it.hint ? el("span", {}, [it.label, el("small", {}, it.hint)]) : it.label);
        o.addEventListener("mousedown", function (e) { e.preventDefault(); });
        // on click, and not passed on: a <label> around the control would otherwise open it again
        o.addEventListener("click", function (e) { e.preventDefault(); e.stopPropagation(); close(); pick(it); });
        list.append(o);
      });
      list.hidden = !items.length;
      owner.setAttribute("aria-expanded", String(!!items.length));
      if (items.length) {
        if (list.matches("[popover]") && !list.matches(":popover-open")) list.showPopover();
        place();
        window.addEventListener("scroll", moved, true);
        window.addEventListener("resize", moved);
      }
      mark(Math.max(0, items.findIndex(function (i) { return i.selected; })));
    }
    function key(e) {
      if (list.hidden) return false;
      if (e.key === "ArrowDown") mark(active + 1);
      else if (e.key === "ArrowUp") mark(active - 1);
      else if (e.key === "Home") mark(0);
      else if (e.key === "End") mark(-1);
      else if (e.key === "Escape") close();
      else if (e.key === "Enter" && active >= 0) { close(); pick(shown[active]); }
      else return false;
      e.preventDefault();
      e.stopPropagation();
      return true;
    }
    owner.addEventListener("blur", close);
    return {open: open, close: close, key: key, isOpen: function () { return !list.hidden; }};
  }

  // what a <label> says, without the controls inside it
  function labelText(node) {
    var label = node.labels && node.labels[0];
    if (!label) return "";
    var copy = label.cloneNode(true);
    copy.querySelectorAll("select,button,input,.rk-sel").forEach(function (x) { x.remove(); });
    return copy.textContent.trim().replace(/\s+/g, " ");
  }
  // Every <select> on the page, and any added later, as our dropdown.
  function auto() {
    var run = function () {
      document.querySelectorAll("select:not([data-rk]):not(.sr-only)").forEach(function (node) {
        select(node);
        node.parentElement.classList.add("rk-inline");
      });
    };
    run();
    new MutationObserver(run).observe(document.body, {childList: true, subtree: true});
  }

  // Draw a native <select> as our own dropdown. The select stays as the value: reading, setting and "change" work.
  function select(node) {
    if (node.dataset.rk) return node;
    node.dataset.rk = "1";
    var host = el("span", {"class": "rk-sel"});
    var button = el("button", {type: "button", "class": "rk-btn", role: "combobox", "aria-haspopup": "listbox"});
    var span = node.parentElement && node.parentElement.querySelector(":scope > span:not(.rk-sel)");
    if (span && !node.getAttribute("aria-label")) { span.id = span.id || nid(); button.setAttribute("aria-labelledby", span.id); } else button.setAttribute("aria-label", node.getAttribute("aria-label") || labelText(node) || "Choose");
    var text = el("span", {});
    button.append(text);
    node.before(host);
    host.append(button, node);
    var pop = popup(host, button, function (it) {
      if (node.value === it.value) return;
      node.value = it.value;
      node.dispatchEvent(new Event("input", {bubbles: true}));
      node.dispatchEvent(new Event("change", {bubbles: true}));
    });
    var draw = function () { var o = node.options[node.selectedIndex]; text.textContent = o ? o.textContent : ""; };
    var items = function () {
      return Array.prototype.map.call(node.options, function (o) {
        return {value: o.value, label: o.textContent, hint: o.title, selected: o.selected, group: o.parentElement.tagName === "OPTGROUP" ? o.parentElement.label : ""};
      });
    };
    button.addEventListener("click", function () { if (pop.isOpen()) pop.close(); else pop.open(items()); });
    button.addEventListener("keydown", function (e) {
      if (pop.key(e)) return;
      if (e.key === "ArrowDown" || e.key === "ArrowUp") { e.preventDefault(); pop.open(items()); }
    });
    var proto = Object.getOwnPropertyDescriptor(HTMLSelectElement.prototype, "value");
    Object.defineProperty(node, "value", {configurable: true, get: function () { return proto.get.call(node); }, set: function (v) { proto.set.call(node, v); draw(); }});
    node.addEventListener("change", draw);
    var mirror = function () { host.hidden = node.hidden; button.disabled = node.disabled; if (node.title) button.title = node.title; draw(); };
    new MutationObserver(mirror).observe(node, {attributes: true, attributeFilter: ["hidden", "disabled", "title"]});
    mirror();
    new MutationObserver(draw).observe(node, {childList: true, subtree: true});
    draw();
    return node;
  }

  // Removable values inside one input; pick a suggestion or type your own.
  function chips(o) {
    var values = (o.values || []).slice();
    var box = el("div", {"class": "rk-chips rk-wrap"});
    var input = el("input", {"class": "rk-type", role: "combobox", "aria-label": "Add to " + o.label, placeholder: o.placeholder || "Add…", autocomplete: "off"});
    box.append(input);
    var pop = popup(box, input, function (it) { add(it.value); });
    function changed() { draw(); o.onChange(values.slice()); }
    function add(v) {
      v = v.trim();
      input.value = "";
      pop.close();
      if (v && values.indexOf(v) < 0) { values.push(v); changed(); }
    }
    function draw() {
      box.querySelectorAll(".rk-chip").forEach(function (c) { c.remove(); });
      values.forEach(function (v, i) {
        input.before(el("span", {"class": "rk-chip"}, [v, btn("×", {"class": "rk-x", "aria-label": "Remove " + v}, function () { values.splice(i, 1); changed(); })]));
      });
    }
    function offer() {
      var typed = input.value.trim().toLowerCase();
      pop.open((o.suggestions || []).filter(function (s) { return values.indexOf(s) < 0 && s.toLowerCase().indexOf(typed) >= 0; })
        .map(function (s) { return {value: s, label: s}; }));
    }
    input.addEventListener("focus", offer);
    input.addEventListener("input", offer);
    input.addEventListener("keydown", function (e) {
      if (e.key === "Enter" && input.value.trim()) { e.preventDefault(); add(input.value); return; }
      if (e.key === ",") { e.preventDefault(); add(input.value); return; }
      if (pop.key(e)) return;
      if (e.key === "Backspace" && !input.value && values.length) { values.pop(); changed(); }
    });
    input.addEventListener("blur", function () { if (input.value.trim()) add(input.value); });
    draw();
    return box;
  }

  // Free text with suggestions to pick from.
  function combo(o) {
    var host = el("div", {"class": "rk-wrap"});
    var input = el("input", {"class": "rk-text", role: "combobox", "aria-label": o.label, autocomplete: "off", placeholder: o.placeholder || "Format's own"});
    input.value = o.value || "";
    host.append(input);
    var pop = popup(host, input, function (it) { input.value = it.value; o.onChange(it.value); });
    var offer = function () {
      pop.open((o.suggestions || []).map(function (s) { return {value: s, label: s, selected: s === input.value}; }));
    };
    input.addEventListener("focus", offer);
    input.addEventListener("click", offer);
    input.addEventListener("keydown", function (e) { pop.key(e); });
    input.addEventListener("input", function () { pop.close(); o.onChange(input.value.trim()); });
    return host;
  }

  function stepper(o) {
    var input = el("input", {type: "number", "aria-label": o.label, min: o.min, max: o.max, step: o.step || 1, placeholder: "–"});
    input.value = o.value === undefined ? "" : o.value;
    function set(v) {
      if (v !== undefined) v = Math.min(o.max, Math.max(o.min, v));
      input.value = v === undefined ? "" : v;
      o.onChange(v);
    }
    var by = function (d) { set(input.value === "" ? o.min : Number(input.value) + d * (o.step || 1)); };
    input.addEventListener("change", function () { set(input.value === "" ? undefined : Math.round(Number(input.value))); });
    return el("span", {"class": "rk-step"}, [btn("−", {"aria-label": "Less " + o.label}, function () { by(-1); }), input,
      btn("+", {"aria-label": "More " + o.label}, function () { by(1); })]);
  }

  // One number per position, newest first; positions can be added and removed.
  function positions(o) {
    var box = el("div", {"class": "rk-row"}), values = (o.values || []).slice();
    function draw() {
      box.replaceChildren();
      values.forEach(function (v, i) {
        box.append(el("span", {"class": "rk-pos"}, ["#" + (i + 1), stepper({label: o.label + " " + (i + 1), value: v, min: o.min, max: o.max, step: o.step,
          onChange: function (n) { values[i] = n === undefined ? 0 : n; o.onChange(values.slice()); }})]));
      });
      if (values.length < 12) box.append(btn("+ Position", {"class": "btn sm"}, function () { values.push(values.length ? values[values.length - 1] : o.start); draw(); o.onChange(values.slice()); }));
      if (values.length > 1) box.append(btn("Remove last", {"class": "btn sm quiet"}, function () { values.pop(); draw(); o.onChange(values.slice()); }));
    }
    draw();
    return box;
  }

  function slider(o) {
    var input = el("input", {type: "range", min: o.min, max: o.max, step: o.step, "aria-label": o.label});
    var out = el("output", {});
    var unset = o.fallback === undefined ? (o.min + o.max) / 2 : o.fallback;
    input.value = o.value === undefined ? unset : o.value;
    out.textContent = o.value !== undefined ? o.value + (o.unit || "") : o.fallback === undefined ? "default" : o.fallback + (o.unit || "") + " (default)";
    input.addEventListener("input", function () { var v = Number(input.value); out.textContent = v + (o.unit || ""); o.onChange(v); });
    return el("div", {"class": "rk-slide"}, [input, out]);
  }

  function toggle(o) {
    var b = el("button", {type: "button", "class": "rk-switch", role: "switch", "aria-checked": String(!!o.value)}, [el("i", {"aria-hidden": "true"}), el("span", {}, o.label)]);
    b.addEventListener("click", function () {
      var on = b.getAttribute("aria-checked") !== "true";
      b.setAttribute("aria-checked", String(on));
      o.onChange(on);
    });
    return b;
  }

  // Pick one of a few; `multi` picks any of them.
  function segmented(o) {
    var box = el("div", {"class": "rk-seg", role: "group", "aria-label": o.label});
    var value = o.multi ? (o.value || []).slice() : o.value;
    var on = function (v) { return o.multi ? value.indexOf(v) >= 0 : value === v; };
    var buttons = o.choices.map(function (c) {
      var b = btn(c[1], {"aria-pressed": String(on(c[0]))}, function () {
        if (o.multi) { var i = value.indexOf(c[0]); if (i < 0) value.push(c[0]); else value.splice(i, 1); }
        else value = c[0];
        buttons.forEach(function (x, n) { x.setAttribute("aria-pressed", String(on(o.choices[n][0]))); });
        o.onChange(o.multi ? value.slice() : value);
      });
      box.append(b);
      return b;
    });
    return box;
  }

  function color(o) {
    var picker = el("input", {type: "color", "class": "rk-color", "aria-label": o.label + ": color picker"});
    var hex = el("input", {"class": "rk-text", "aria-label": o.label + ": hex value", placeholder: "Format's own", maxlength: "7", style: "width:9em"});
    var row = el("div", {"class": "rk-row"}), swatches = [];
    function show(v) {
      hex.value = v || "";
      if (v) picker.value = v;
      swatches.forEach(function (s) { s.setAttribute("aria-pressed", String(s.dataset.c === v)); });
    }
    function set(v) { show(v); o.onChange(v); }
    (o.swatches || []).forEach(function (c) {
      var s = btn("", {"class": "rk-swatch", "aria-label": c[1], title: c[1], style: "background:" + c[0]}, function () { set(c[0]); });
      s.dataset.c = c[0];
      swatches.push(s);
      row.append(s);
    });
    picker.addEventListener("input", function () { set(picker.value); });
    hex.addEventListener("change", function () { var v = hex.value.trim(); if (!v || /^#[0-9a-fA-F]{6}$/.test(v)) set(v || undefined); else show(o.value); });
    row.append(picker, hex);
    show(o.value);
    return row;
  }

  // Our own dialog. Resolves to the typed text (ask for input), true, or null when cancelled.
  function dialog(o) {
    return new Promise(function (done) {
      var result = null, id = nid();
      var input = o.input === undefined ? null : el("input", {"class": "rk-text", id: "rtk-ask-input", "aria-label": o.text || o.title});
      var settled = false;
      // finish when a button is pressed: the close event can lag behind (it waits for the browser to draw)
      var finish = function () { if (!settled) { settled = true; dlg.remove(); done(result); } };
      var shut = function () { dlg.close(); finish(); };
      var close = btn("✕", {"class": "x", "aria-label": "Close"}, function () { shut(); });
      var accept = function () {
        if (input && !input.value.trim()) return input.focus();
        result = input ? input.value.trim() : true;
        shut();
      };
      var body = el("div", {"class": "rk-body"}, [o.text ? el("p", {}, o.text) : "", input || "", el("div", {"class": "rk-foot"}, [
        btn("Cancel", {"class": "btn"}, shut),
        btn(o.ok || "OK", {"class": "btn " + (o.danger ? "danger" : "primary"), id: "rtk-ask-ok"}, accept)])]);
      var dlg = el("dialog", {"class": "rk-ask", "data-rtk": "", "aria-labelledby": id}, [el("div", {"class": "dlg-head"}, [el("h2", {id: id}, o.title), close]), body]);
      dlg.addEventListener("keydown", function (e) { e.stopPropagation(); if (e.key === "Enter" && input) { e.preventDefault(); accept(); } });
      dlg.addEventListener("close", finish);  // Esc
      document.body.append(dlg);
      dlg.showModal();
      if (input) { input.value = o.input; input.focus(); input.select(); }
    });
  }

  // Proxima Nova missing: the format's tighter fallback applies (its own script can't run in the frame).
  var narrow = null;
  function fallback() {
    if (narrow === null) {
      var c = document.createElement("canvas").getContext("2d"), probe = "Hamburgefonstiv 0123456789 wmWM";
      c.font = "40px monospace";
      var mono = c.measureText(probe).width;
      c.font = '40px "Proxima Nova", monospace';
      narrow = Math.abs(c.measureText(probe).width - mono) < 0.5;
    }
    return narrow;
  }
  // Show a rendered page in `frame` (sandbox="allow-same-origin": it is measured, its scripts never run).
  // `done` gets {pages, spare} in points, or null when the html isn't a page.
  function pagePreview(frame, html, done) {
    var isPage = html.indexOf("class=\"page\"") >= 0;
    html = html.replace(/<script\b[\s\S]*?<\/script>/gi, "");  // the frame blocks them, and logs that it did
    var zoom = isPage ? Math.min(1, Math.max(0.2, (frame.clientWidth - 24) / 840)) : 1;
    if (isPage && window.ResizeObserver && !frame.rtkSized) {
      frame.rtkSized = new ResizeObserver(function () {
        var d = frame.contentDocument;
        if (d && d.querySelector(".page")) d.documentElement.style.zoom = Math.min(1, Math.max(0.2, (frame.clientWidth - 24) / 840));
      });
      frame.rtkSized.observe(frame);
    }
    if (fallback()) html = html.replace('<html lang="en">', '<html lang="en" class="fallback">');
    frame.onload = function () {
      var d = frame.contentDocument, page = d && d.querySelector(".page"), content = page && d.getElementById("content");
      if (!content) return done && done(null);
      var h1 = d.querySelector("h1");
      if (h1) {
        var size = parseFloat(frame.contentWindow.getComputedStyle(h1).fontSize);
        while (h1.scrollWidth > h1.clientWidth && size > 18) { size -= 0.5; h1.style.fontSize = size + "px"; }
      }
      var bottom = parseFloat(frame.contentWindow.getComputedStyle(page).paddingBottom);
      var room = page.clientHeight - bottom - content.offsetTop, over = content.scrollHeight - room;
      if (over > 0) { page.style.height = "auto"; page.style.minHeight = "11in"; }
      if (done) done({pages: over > 0 ? 1 + Math.ceil(over / (page.clientWidth * 11 / 8.5 - 100)) : 1, spare: Math.round(-over * 0.75)});
    };
    frame.srcdoc = html.replace("</head>", "<style>html{zoom:" + zoom + "}.fit{display:none}.page{margin:8px auto}</style></head>");
  }
  function fitText(fit) {
    if (!fit) return "";
    return fit.spare >= 0 ? "Fits on one page, " + fit.spare + "pt to spare" : "Over one page by about " + -fit.spare + "pt (" + fit.pages + " pages)";
  }

  window.RTKUI = {auto: auto, pagePreview: pagePreview, fitText: fitText, el: el, select: select, chips: chips, combo: combo, stepper: stepper, positions: positions, slider: slider, toggle: toggle,
    segmented: segmented, color: color, dialog: dialog};
})();
