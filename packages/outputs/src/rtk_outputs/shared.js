// Shared by the results page (index.html) and the preferences page (preferences.html):
// the browser's File System Access API (Chrome and Edge, also on file:// pages) and the
// IndexedDB store both pages keep their connections in. Both pages live in the same
// folder, so a folder or file connected on one is there on the other too.
// TEMPLATE: edit this file in packages/outputs/src/rtk_outputs/; the viewer output
// copies it next to index.html.
"use strict";

const fsSupported = () => typeof window.showOpenFilePicker === "function" || typeof window.showDirectoryPicker === "function";

let IDB = null;
// Browser storage can be slow, blocked or missing (private windows, some file:// setups):
// never wait on it for long; the page then keeps connections for this visit only.
const within = (p, ms = 1500) => Promise.race([p, new Promise((_, rej) => setTimeout(() => rej(new Error("storage timed out")), ms))]);
function idb() {
  if (!IDB) IDB = within(new Promise((res, rej) => {
    let r;
    try { r = indexedDB.open("jobwatch-files", 1); } catch (e) { rej(e); return; }
    r.onupgradeneeded = () => { r.result.createObjectStore("handles"); r.result.createObjectStore("backups"); };
    r.onsuccess = () => res(r.result);
    r.onerror = () => rej(r.error);
  }));
  return IDB;
}
async function idbReq(store, mode, fn) {
  const db = await idb();
  return within(new Promise((res, rej) => {
    const tx = db.transaction(store, mode);
    let req;
    try { req = fn(tx.objectStore(store)); } catch (e) { rej(e); return; }  // e.g. a handle that can't be stored
    tx.oncomplete = () => res(req && req.result);
    tx.onerror = tx.onabort = () => rej(tx.error);
  }));
}
const idbPut = (store, key, v) => idbReq(store, "readwrite", st => st.put(v, key)).catch(() => null);
const idbDel = (store, key) => idbReq(store, "readwrite", st => st.delete(key)).catch(() => null);
async function idbEntries(store) {
  try {
    const keys = await idbReq(store, "readonly", st => st.getAllKeys());
    const vals = await idbReq(store, "readonly", st => st.getAll());
    return (keys || []).map((k, i) => [k, vals[i]]);
  } catch (e) { return []; }
}

async function permitted(handle, ask) {
  if (!handle) return false;
  try {
    const o = {mode: "readwrite"};
    if (!handle.queryPermission) return true;
    let p = await handle.queryPermission(o);
    if (p === "prompt" && ask && handle.requestPermission) p = await handle.requestPermission(o);
    return p === "granted";
  } catch (e) { return false; }
}

const readText = async fh => (await fh.getFile()).text();

async function writeText(fh, text) { const w = await fh.createWritable(); await w.write(text); await w.close(); }


// A dated copy beside a file (<name>.bak-YYYYMMDD), before the day's first change,
// when the file was reached through a folder handle (loc.dir). Never throws.
async function datedCopy(loc, text, ymd) {
  if (!loc || !loc.dir || !text) return;
  const name = `${loc.name}.bak-${ymd.replace(/-/g, "")}`;
  let exists = true;
  try { await loc.dir.getFileHandle(name); } catch (e) { exists = false; }
  if (!exists) { try { await writeText(await loc.dir.getFileHandle(name, {create: true}), text); } catch (e) { /* the browser copy has it */ } }
}

// ---- dialogs: open with focus on the first meaningful control, not the close button
// (a dialog's own [autofocus] wins; then the first field or button in its body; then
// its primary button). Applies to every showModal() on both pages.
const DIALOG_FOCUS = "input:not([type=hidden]):not([type=file]):not(:disabled), select:not(:disabled), textarea:not(:disabled), " +
  "button:not(:disabled):not(.x):not(.info), a[href], [tabindex]:not([tabindex='-1'])";
function focusFirst(dlg) {
  const visible = el => el && el.offsetParent !== null;
  const pick = dlg.querySelector("[autofocus]") ||
    [...dlg.querySelectorAll(".dlg-body " + DIALOG_FOCUS.split(", ").join(", .dlg-body "))].find(visible) ||
    [...dlg.querySelectorAll(".dlg-foot .btn.primary:not(:disabled), .dlg-foot .btn:not(:disabled)")].find(visible);
  if (pick) pick.focus({preventScroll: true, focusVisible: false});
  else { dlg.setAttribute("tabindex", "-1"); dlg.focus({preventScroll: true}); }
}
if (typeof HTMLDialogElement !== "undefined" && !HTMLDialogElement.prototype._rtkFocus) {
  const showModal = HTMLDialogElement.prototype.showModal;
  HTMLDialogElement.prototype.showModal = function (...args) {
    const r = showModal.apply(this, args);
    focusFirst(this);
    return r;
  };
  HTMLDialogElement.prototype._rtkFocus = true;
}
// An ⓘ button whose tooltip holds the longer explanation (shared.css .tipwrap / .tip).
function infoBtn(text, {label = "More about this", right = false} = {}) {
  const wrap = document.createElement("span");
  wrap.className = "tipwrap" + (right ? " right" : "");
  const id = "tip" + Math.random().toString(36).slice(2, 9);
  const b = document.createElement("button");
  b.type = "button"; b.className = "info"; b.textContent = "i";
  b.setAttribute("aria-label", label); b.setAttribute("aria-describedby", id);
  const t = document.createElement("span");
  t.className = "tip"; t.id = id; t.setAttribute("role", "tooltip");
  for (const para of String(text).split("\n\n")) { const p = document.createElement("p"); p.textContent = para; t.append(p); }
  wrap.append(b, t);
  return wrap;
}

// ---- when this browser last read and wrote each file (both pages; shown on the Files page)
const FILE_ACT_KEY = "jobwatch.fileactivity";
function fileActivity() {
  try { return JSON.parse(localStorage.getItem(FILE_ACT_KEY)) || {}; } catch (e) { return {}; }
}
function noteFile(kind, what) {
  try {
    const all = fileActivity();
    all[kind] = {...(all[kind] || {}), [what]: new Date().toISOString()};
    localStorage.setItem(FILE_ACT_KEY, JSON.stringify(all));
  } catch (e) { /* not kept */ }
}
