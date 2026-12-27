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
