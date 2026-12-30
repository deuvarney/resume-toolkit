// Reading a toolkit.toml and changing values in place, keeping every other byte: the Profiles page's writer,
// also used by the results page's "Edit profile". window.RTKTOML holds it.
(function () {
"use strict";
const clone = v => v === undefined ? undefined : JSON.parse(JSON.stringify(v));
const isObj = v => v !== null && typeof v === "object" && !Array.isArray(v);
function same(a, b) {
  if (a === b) return true;
  if (typeof a === "number" && typeof b === "number") return Number.isNaN(a) && Number.isNaN(b);
  if (typeof a !== typeof b || a === null || b === null || typeof a !== "object") return false;
  if (Array.isArray(a) !== Array.isArray(b)) return false;
  const ka = Object.keys(a), kb = Object.keys(b);
  return ka.length === kb.length && ka.every(k => Object.prototype.hasOwnProperty.call(b, k) && same(a[k], b[k]));
}
const has = (o, k) => Object.prototype.hasOwnProperty.call(o, k);
// ===================================================================== TOML
// A scanner for the TOML a config uses (tables, arrays of tables, dotted and quoted keys,
// strings of all four kinds, numbers, booleans, dates kept as text, arrays over several
// lines with comments, inline tables) that also records where each table and key/value
// sits in the text, so an edit can replace just that value and leave every other byte.
class TomlError extends Error {}
function tomlScan(text) {
  const n = text.length;
  let i = 0;
  const fail = m => { throw new TomlError(`line ${text.slice(0, i).split("\n").length}: ${m}`); };
  const data = {};
  const tables = [{path: [], aot: false, start: 0, hdrEnd: 0, end: n, entries: [], header: false}];
  const defined = new Set();
  let cur = data, curT = tables[0];
  const ws = () => { while (i < n && (text[i] === " " || text[i] === "\t")) i++; };
  const comment = () => { if (text[i] === "#") while (i < n && text[i] !== "\n") i++; };
  const eol = () => {
    ws(); comment();
    if (i >= n) return;
    if (text[i] === "\r" && text[i + 1] === "\n") { i += 2; return; }
    if (text[i] === "\n") { i++; return; }
    fail(`unexpected “${text[i]}”`);
  };
  const skipBlank = () => {
    for (;;) { ws(); comment(); if (text[i] === "\r" && text[i + 1] === "\n") i += 2; else if (text[i] === "\n") i++; else return; }
  };
  function escape() {
    const c = text[i++];
    const map = {b: "\b", t: "\t", n: "\n", f: "\f", r: "\r", '"': '"', "\\": "\\"};
    if (has(map, c)) return map[c];
    if (c === "u" || c === "U") {
      const len = c === "u" ? 4 : 8, hex = text.slice(i, i + len);
      if (hex.length !== len || !/^[0-9a-fA-F]+$/.test(hex)) fail("bad \\u escape");
      i += len;
      return String.fromCodePoint(parseInt(hex, 16));
    }
    fail("bad escape \\" + c);
  }
  function str() {
    if (text.startsWith('"""', i)) {
      i += 3;
      if (text[i] === "\r" && text[i + 1] === "\n") i += 2; else if (text[i] === "\n") i++;
      let out = "";
      for (;;) {
        if (i >= n) fail("unterminated string");
        if (text.startsWith('"""', i)) { let q = 3; while (text[i + q] === '"' && q < 5) q++; out += '"'.repeat(q - 3); i += q; return out; }
        if (text[i] === "\\") {
          i++;
          if (/[ \t\r\n]/.test(text[i])) { while (i < n && /[ \t\r\n]/.test(text[i])) i++; continue; }
          out += escape(); continue;
        }
        out += text[i++];
      }
    }
    if (text.startsWith("'''", i)) {
      i += 3;
      if (text[i] === "\r" && text[i + 1] === "\n") i += 2; else if (text[i] === "\n") i++;
      const end = text.indexOf("'''", i);
      if (end < 0) fail("unterminated string");
      let q = 3; while (text[end + q] === "'" && q < 5) q++;
      const out = text.slice(i, end) + "'".repeat(q - 3);
      i = end + q; return out;
    }
    if (text[i] === '"') {
      i++; let out = "";
      for (;;) {
        if (i >= n || text[i] === "\n") fail("unterminated string");
        const c = text[i];
        if (c === '"') { i++; return out; }
        if (c === "\\") { i++; out += escape(); continue; }
        out += c; i++;
      }
    }
    if (text[i] === "'") {
      i++;
      const end = text.indexOf("'", i), nl = text.indexOf("\n", i);
      if (end < 0 || (nl >= 0 && nl < end)) fail("unterminated string");
      const out = text.slice(i, end); i = end + 1; return out;
    }
    return null;
  }
  function key() {
    const parts = [];
    for (;;) {
      ws();
      let k;
      if (text[i] === '"' || text[i] === "'") {
        if (text.startsWith('"""', i) || text.startsWith("'''", i)) fail("a key can't be a multi-line string");
        k = str();
      } else {
        const m = /^[A-Za-z0-9_-]+/.exec(text.slice(i, i + 200));
        if (!m) fail("expected a key");
        k = m[0]; i += k.length;
      }
      parts.push(k);
      ws();
      if (text[i] === ".") { i++; continue; }
      return parts;
    }
  }
  function value() {
    const c = text[i];
    if (c === '"' || c === "'") return str();
    if (c === "[") {
      i++; const arr = [];
      for (;;) {
        skipBlank();
        if (text[i] === "]") { i++; return arr; }
        arr.push(value());
        skipBlank();
        if (text[i] === ",") { i++; continue; }
        if (text[i] === "]") { i++; return arr; }
        fail("expected , or ] in an array");
      }
    }
    if (c === "{") {
      i++; const t = {};
      ws();
      if (text[i] === "}") { i++; return t; }
      for (;;) {
        const k = key();
        if (text[i] !== "=") fail("expected = in an inline table");
        i++; ws();
        setIn(t, k, value());
        ws();
        if (text[i] === ",") { i++; ws(); continue; }
        if (text[i] === "}") { i++; return t; }
        fail("expected , or } in an inline table");
      }
    }
    const rest = text.slice(i, i + 64);
    let m;
    if ((m = /^(true|false)(?![\w-])/.exec(rest))) { i += m[0].length; return m[0] === "true"; }
    if ((m = /^\d{4}-\d{2}-\d{2}(?:[Tt ]\d{2}:\d{2}(?::\d{2}(?:\.\d+)?)?(?:[Zz]|[+-]\d{2}:\d{2})?)?(?![\d])|^\d{2}:\d{2}:\d{2}(?:\.\d+)?/.exec(rest))) {
      i += m[0].length; return m[0];  // dates and times: kept as text
    }
    if ((m = /^[+-]?(?:inf|nan)(?![\w])/.exec(rest))) { i += m[0].length; return m[0].includes("nan") ? NaN : m[0].startsWith("-") ? -Infinity : Infinity; }
    if ((m = /^0x[0-9A-Fa-f_]+|^0o[0-7_]+|^0b[01_]+/.exec(rest))) { i += m[0].length; return Number(m[0].replace(/_/g, "")); }
    if ((m = /^[+-]?\d[\d_]*(?:\.\d[\d_]*)?(?:[eE][+-]?\d[\d_]*)?(?![\w.:-])/.exec(rest))) { i += m[0].length; return Number(m[0].replace(/_/g, "")); }
    fail("expected a value");
  }
  function setIn(obj, keys, v) {
    let o = obj;
    for (const k of keys.slice(0, -1)) {
      if (!has(o, k)) o[k] = {};
      else if (!isObj(o[k])) fail(`${keys.join(".")} sits inside a value that isn't a table`);
      o = o[k];
    }
    const last = keys.at(-1);
    if (has(o, last)) fail(`${keys.join(".")} is set twice`);
    o[last] = v;
  }
  function tableAt(path, aot) {
    let o = data;
    path.forEach((k, idx) => {
      if (idx === path.length - 1 && aot) {
        if (!has(o, k)) o[k] = [];
        if (!Array.isArray(o[k])) fail(`[[${path.join(".")}]] isn't an array of tables`);
        o[k].push({}); o = o[k].at(-1); return;
      }
      if (!has(o, k)) o[k] = {};
      const v = o[k];
      if (Array.isArray(v) && v.length && isObj(v.at(-1))) { o = v.at(-1); return; }
      if (!isObj(v)) fail(`[${path.join(".")}]: ${k} isn't a table`);
      o = v;
    });
    return o;
  }
  for (;;) {
    skipBlank();
    if (i >= n) break;
    const lineStart = text.lastIndexOf("\n", i - 1) + 1;
    if (text[i] === "[") {
      const aot = text[i + 1] === "[";
      i += aot ? 2 : 1;
      const path = key();
      if (text[i] !== "]" || (aot && text[i + 1] !== "]")) fail("expected ] after a table name");
      i += aot ? 2 : 1;
      eol();
      const id = JSON.stringify(path);
      if (!aot) { if (defined.has(id)) fail(`[${path.join(".")}] is defined twice`); defined.add(id); }
      curT.end = lineStart;
      curT = {path, aot, start: lineStart, hdrEnd: i, end: n, entries: [], header: true};
      tables.push(curT);
      cur = tableAt(path, aot);
      continue;
    }
    const keys = key();
    if (text[i] !== "=") fail(`expected = after ${keys.join(".")}`);
    i++; ws();
    const vStart = i;
    const v = value();
    const vEnd = i;
    eol();
    setIn(cur, keys, v);
    curT.entries.push({keys, lineStart, vStart, vEnd, lineEnd: i});
  }
  return {data, tables};
}
const tomlParse = text => tomlScan(text).data;

// ---- writing values in the file's style
const bareKey = k => /^[A-Za-z0-9_-]+$/.test(k);
function basicString(s) {
  return '"' + s.replace(/[\\"\x00-\x1f\x7f]/g, c => ({"\\": "\\\\", '"': '\\"', "\n": "\\n", "\t": "\\t", "\r": "\\r", "\b": "\\b", "\f": "\\f"})[c]
    || "\\u" + c.charCodeAt(0).toString(16).padStart(4, "0")) + '"';
}
// Strings in the file's quote style where nothing needs escaping, else whichever needs none.
function fmtString(s, quote = "'") {
  if (quote === '"' && !/[\\"\x00-\x1f\x7f]/.test(s)) return `"${s}"`;
  return /['\x00-\x1f\x7f]/.test(s) ? basicString(s) : `'${s}'`;
}
const fmtKey = k => bareKey(k) ? k : basicString(k);
const fmtNumber = v => Number.isFinite(v) ? String(v) : Number.isNaN(v) ? "nan" : (v > 0 ? "inf" : "-inf");
// The style of a value already in the file: its quotes, and for arrays over several lines
// "block" ([ newline, items indented, ] alone) or "hang" (items after [, continued under it).
function styleOf(old, col) {
  const quote = /"/.test(old) && !/'/.test(old) ? '"' : "'";
  if (!old.startsWith("[") || !old.includes("\n")) return {quote, layout: "inline"};
  if (/^\[[ \t]*(#.*)?\r?\n/.test(old)) {
    const m = /\n([ \t]+)\S/.exec(old);
    return {quote, layout: "block", inner: m ? m[1] : "  "};
  }
  return {quote, layout: "hang", col: col + 1};
}
// The quotes most values in the file use, for values written fresh.
function fileQuote(text) {
  const d = (text.match(/=\s*\[?\s*"/g) || []).length, q = (text.match(/=\s*\[?\s*'/g) || []).length;
  return d > q ? '"' : "'";
}
function fmtValue(v, {style = {quote: "'", layout: "inline"}, indent = ""} = {}) {
  const q = style.quote || "'";
  if (typeof v === "string") return fmtString(v, q);
  if (typeof v === "boolean") return v ? "true" : "false";
  if (typeof v === "number") return fmtNumber(v);
  if (Array.isArray(v)) {
    const items = v.map(x => fmtValue(x, {style: {quote: q, layout: "inline"}}));
    const one = "[" + items.join(", ") + "]";
    const layout = style.layout === "inline" ? (one.length + indent.length <= 96 ? "inline" : "block") : style.layout;
    if (layout === "inline" || !items.length) return one;
    const width = 88, lead = layout === "hang" ? " ".repeat(style.col || 1) : (style.inner || indent + "  ");
    const lines = [];
    let line = "";
    for (const it of items) {
      const room = (layout === "hang" && !lines.length ? (style.col || 1) : lead.length) + line.length + it.length + 2;
      if (line && room > width) { lines.push(line); line = ""; }
      line += (line ? ", " : "") + it;
    }
    if (line) lines.push(line);
    if (layout === "hang") return "[" + lines.map((l, k) => (k ? lead : "") + l).join(",\n") + "]";
    return "[\n" + lines.map(l => lead + l).join(",\n") + "\n" + indent + "]";
  }
  if (isObj(v)) {
    const parts = Object.entries(v).map(([k, x]) => `${fmtKey(k)} = ${fmtValue(x, {style: {quote: q, layout: "inline"}})}`);
    return parts.length ? "{ " + parts.join(", ") + " }" : "{}";
  }
  throw new TomlError("can't write this value: " + JSON.stringify(v));
}
const header = path => "[" + path.map(fmtKey).join(".") + "]";
const samePath = (a, b) => a.length === b.length && a.every((x, i) => x === b[i]);
const startsWith = (a, prefix) => prefix.length <= a.length && prefix.every((x, i) => x === a[i]);
function getIn(o, path) { for (const k of path) { if (!isObj(o) || !has(o, k)) return undefined; o = o[k]; } return o; }
const tableOf = (sc, path) => sc.tables.find(x => !x.aot && samePath(x.path, path) && (x.header || !path.length));

class Refusal extends Error {}
// Where a new [path] goes: after the last table sharing the longest prefix with it (so
// [profiles.x.plugins.y] follows [profiles.x]), else at the end of the file.
function tableInsertAt(text, sc, path) {
  for (let len = path.length - 1; len >= 1; len--) {
    const near = sc.tables.filter(t => t.header && startsWith(t.path, path.slice(0, len)));
    if (near.length) { const t = near.at(-1); return t.entries.length ? t.entries.at(-1).lineEnd : t.hdrEnd; }
  }
  return text.length;
}
function insertText(text, at, chunk) {
  let before = text.slice(0, at);
  if (before && !before.endsWith("\n")) before += "\n";
  return before + chunk + text.slice(at);
}
// Set one key in table `path` ([] = the top of the file): replace the value in place
// (what follows it on the line, e.g. a comment, stays), or add a line at the end of the
// table, or add the table. Refuses what it can't do without guessing.
function setKey(text, path, k, v) {
  const sc = tomlScan(text);
  const t = tableOf(sc, path);
  if (!t) {
    if (getIn(sc.data, path) !== undefined) throw new Refusal(`[${path.join(".")}] is written inline or with dotted keys, so it isn't changed here`);
    for (let len = 1; len < path.length; len++) {
      const above = getIn(sc.data, path.slice(0, len));
      if (above !== undefined && !isObj(above)) throw new Refusal(`${path.slice(0, len).join(".")} isn't a table`);
    }
    return insertText(text, tableInsertAt(text, sc, path), `\n${header(path)}\n${fmtKey(k)} = ${fmtValue(v, {style: {quote: fileQuote(text), layout: "inline"}})}\n`);
  }
  if (t.entries.some(e => e.keys.length > 1 && e.keys[0] === k)) throw new Refusal(`${[...path, k].join(".")} is written with dotted keys, so it isn't changed here`);
  if (sc.tables.some(x => x.header && startsWith(x.path, [...path, k]))) throw new Refusal(`${[...path, k].join(".")} is a table of its own`);
  const e = t.entries.find(x => x.keys.length === 1 && x.keys[0] === k);
  if (e) {
    const indent = /^[ \t]*/.exec(text.slice(e.lineStart))[0];
    const old = text.slice(e.vStart, e.vEnd), style = styleOf(old, e.vStart - e.lineStart);
    if (typeof v === "string" && !/^["']/.test(old)) style.quote = fileQuote(text);
    return text.slice(0, e.vStart) + fmtValue(v, {style, indent}) + text.slice(e.vEnd);
  }
  return insertText(text, t.entries.length ? t.entries.at(-1).lineEnd : t.hdrEnd,
    `${fmtKey(k)} = ${fmtValue(v, {style: {quote: fileQuote(text), layout: "inline"}})}\n`);
}
// Remove one key's line(s) from table `path`; nothing there: unchanged.
function removeKey(text, path, k) {
  const sc = tomlScan(text);
  const t = tableOf(sc, path);
  if (!t) {
    if (getIn(sc.data, [...path, k]) !== undefined) throw new Refusal(`${[...path, k].join(".")} is written inline, so it isn't removed here`);
    return text;
  }
  const e = t.entries.find(x => x.keys.length === 1 && x.keys[0] === k);
  return e ? text.slice(0, e.lineStart) + text.slice(e.lineEnd) : text;
}
// A table-valued setting (e.g. [plugins.stack.dealbreakers]): key by key when it has its
// own [table] (or none yet), the whole value when it's written inline as `key = {...}`.
function setTable(text, path, k, value) {
  const sc = tomlScan(text), sub = [...path, k];
  const own = sc.tables.find(x => x.header && !x.aot && samePath(x.path, sub));
  const parent = tableOf(sc, path);
  const inline = parent && parent.entries.find(x => x.keys.length === 1 && x.keys[0] === k);
  if (!own && inline) return setKey(text, path, k, value);
  const cur = getIn(sc.data, sub) || {};
  let out = text;
  for (const key of Object.keys(cur)) if (!has(value, key)) out = removeKey(out, sub, key);
  for (const [key, v] of Object.entries(value)) if (!same(cur[key], v)) out = setKey(out, sub, key, v);
  if (!own && !Object.keys(value).length) out = insertText(out, tableInsertAt(out, tomlScan(out), sub), `\n${header(sub)}\n`);
  return out;
}
// ops: [{path, key, value} | {path, key, remove: true}] -> new text (throws Refusal / TomlError)
function applyOps(text, ops) {
  let out = text;
  for (const op of ops) {
    if (op.remove) out = removeKey(out, op.path, op.key);
    else if (isObj(op.value)) out = setTable(out, op.path, op.key, op.value);
    else out = setKey(out, op.path, op.key, op.value);
  }
  return out;
}
// What the parsed file should become: the same ops applied to its data.
function applyOpsToData(data, ops) {
  const d = clone(data);
  for (const op of ops) {
    let o = d;
    for (const p of op.path) { if (!isObj(o[p])) o[p] = {}; o = o[p]; }
    if (op.remove) delete o[op.key]; else o[op.key] = clone(op.value);
  }
  return d;
}
// A dated line under the "# ---- CHANGELOG" block at the top, in the file's own format:
// "# YYYY-MM-DD  text", continued on "#             " lines. No such block: unchanged.
function addChangelog(text, message, ymd) {
  const lines = text.split("\n");
  const start = lines.findIndex(l => /^#.*\bCHANGELOG\b/.test(l));
  if (start < 0) return {text, added: false};
  let rule = -1;
  for (let k = start + 1; k < lines.length; k++) {
    if (/^#\s*-{8,}\s*$/.test(lines[k])) { rule = k; break; }
    if (!lines[k].startsWith("#")) break;
  }
  if (rule < 0) return {text, added: false};
  const lead = `# ${ymd}  `, cont = "#" + " ".repeat(lead.length - 1), width = 86;
  const out = [];
  let line = lead;
  for (const w of message.replace(/\s+/g, " ").trim().split(" ")) {
    if (line !== lead && line !== cont && line.length + 1 + w.length > width) { out.push(line); line = cont; }
    line += (line === lead || line === cont ? "" : " ") + w;
  }
  out.push(line);
  lines.splice(rule, 0, ...out);
  return {text: lines.join("\n"), added: true};
}

window.RTKTOML = {clone, isObj, same, has, TomlError, tomlScan, tomlParse, bareKey, basicString, fmtString, fmtKey, fmtNumber, styleOf, fileQuote, fmtValue, header, samePath, startsWith, getIn, tableOf, Refusal, tableInsertAt, insertText, setKey, removeKey, setTable, applyOps, applyOpsToData, addChangelog};
})();
