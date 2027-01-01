// The visual walkthrough (make walkthrough): does the testing guide's browser steps in real Chrome with real mouse
// and keyboard events, screenshots each one and writes an HTML report. Unlike the page tests, a button hidden under
// something else fails here. Opt-in: nothing else runs it. Made-up data only, on a throwaway home folder.
//
//   node --experimental-websocket scripts/walkthrough/run.mjs [--only results,prepare] [--out walkthrough-out]
//                                                             [--jobs 1] [--shuffle 7]
//
// Every step starts on a fresh copy of the home folder with the browser's storage cleared, so any step passes alone,
// in any order (--shuffle proves it). It runs up to 5 steps at once (--jobs), each worker with its own home, server
// and Chrome.
// A step is named after its row in docs/testing/<guide>.md: "results#6". A screenshot shows what happened; whether it
// looks right is for you to judge.

import {execFile, execFileSync, spawn} from "node:child_process";
import {cpSync, existsSync, mkdirSync, mkdtempSync, readdirSync, readFileSync, rmSync, writeFileSync} from "node:fs";
import {availableParallelism, tmpdir} from "node:os";
import {dirname, join, resolve} from "node:path";
import {fileURLToPath} from "node:url";
import {promisify} from "node:util";
import {STEPS} from "./steps.mjs";

const HERE = dirname(fileURLToPath(import.meta.url));
const ROOT = resolve(HERE, "../..");
const arg = (name, fallback) => {
  const i = process.argv.indexOf(`--${name}`);
  return i > 0 ? process.argv[i + 1] : fallback;
};
const OUT = resolve(arg("out", join(ROOT, "walkthrough-out")));
const ONLY = arg("only", "").split(",").filter(Boolean);
// past 5 on a 4-core laptop the time barely drops and the load average climbs from about 12 to 20 and beyond
const JOBS = Math.max(1, Number(arg("jobs", process.env.WALKTHROUGH_JOBS || Math.min(5, availableParallelism()))));
const SHUFFLE = Number(arg("shuffle", 0));
const CHROME = [process.env.CHROME, "/Applications/Google Chrome.app/Contents/MacOS/Google Chrome", "/usr/bin/google-chrome"]
  .find(p => p && existsSync(p));
const sleep = ms => new Promise(r => setTimeout(r, ms));

if (!CHROME) throw new Error("Chrome not found: set CHROME to its path");
rmSync(OUT, {recursive: true, force: true});
mkdirSync(join(OUT, "shots"), {recursive: true});
const work = mkdtempSync(join(tmpdir(), "rtk-walk-"));
const template = join(work, "template");  // prepared once; every step gets a copy
console.log("preparing a throwaway home folder…");
execFileSync("python3", [join(HERE, "prepare.py"), template], {stdio: "inherit"});

const seen = (stream, pattern, what) => new Promise((done, fail) => {
  let text = "";
  const timer = setTimeout(() => fail(new Error(`${what} did not start:\n${text}`)), 60000);
  stream.on("data", d => { text += d; const m = pattern.exec(text); if (m) { clearTimeout(timer); done(m[1]); } });
});

// One browser and one server of their own.
async function start(n) {
  const home = join(work, `home-${n}`);
  cpSync(template, home, {recursive: true});
  const env = {...process.env, RESUME_TOOLKIT_HOME: home, PYTHONUNBUFFERED: "1", WALKTHROUGH_DELAY: "1.5"};
  const server = spawn("uv", ["run", "--quiet", "toolkit-server", "--port", "0", "--no-open"], {cwd: ROOT, env, detached: true});
  const chrome = spawn(CHROME, ["--headless=new", "--disable-gpu", "--no-first-run", "--no-default-browser-check",
    ...(process.env.CI ? ["--no-sandbox"] : []), "--force-prefers-no-reduced-motion", "--remote-debugging-port=0",
    `--user-data-dir=${join(work, `chrome-${n}`)}`, "--window-size=1280,900", "about:blank"], {stdio: ["ignore", "ignore", "pipe"]});
  const worker = {home, env, server, chrome, problems: []};
  workers.push(worker);
  const url = await seen(server.stdout, /(http:\/\/127\.0\.0\.1:\d+\/\?key=[\w-]+)/, "toolkit-server");
  worker.send = await connect(worker);
  await worker.send("Page.addScriptToEvaluateOnNewDocument",
    {source: "try { window.RTK_NO_WHATSNEW = !localStorage.getItem('walk.whatsnew'); } catch (e) { /* about:blank */ }"});
  await worker.send("Page.navigate", {url});  // sets the key cookie
  await sleep(2000);
  worker.page = driver(worker, new URL(url).origin);
  return worker;
}

async function connect(worker) {
  const port = await seen(worker.chrome.stderr, /ws:\/\/127\.0\.0\.1:(\d+)/, "Chrome");
  const target = (await (await fetch(`http://127.0.0.1:${port}/json/list`)).json()).find(t => t.type === "page");
  const ws = new WebSocket(target.webSocketDebuggerUrl), waiting = new Map();
  let nextId = 0;
  const send = (method, params = {}) => new Promise((done, fail) => {
    waiting.set(++nextId, {done, fail});
    ws.send(JSON.stringify({id: nextId, method, params}));
  });
  await new Promise(r => ws.addEventListener("open", r));
  ws.addEventListener("message", e => {
    const m = JSON.parse(e.data), problem = text => worker.problems.push(text);
    if (m.method === "Runtime.exceptionThrown") {
      problem(m.params.exceptionDetails.exception?.description?.split("\n")[0] || m.params.exceptionDetails.text);
    }
    if (m.method === "Runtime.consoleAPICalled" && m.params.type === "error") {
      problem(m.params.args.map(a => a.value ?? a.description).join(" ").slice(0, 200));
    }
    if (m.method === "Log.entryAdded" && m.params.entry.level === "error") {
      problem(`${m.params.entry.text} ${m.params.entry.url || ""}`.replace(/key=[\w-]+/, "key=…").slice(0, 200));
    }
    if (m.method === "Page.javascriptDialogOpening") send("Page.handleJavaScriptDialog", {accept: true});
    const w = waiting.get(m.id);
    if (w) { waiting.delete(m.id); m.error ? w.fail(new Error(m.error.message)) : w.done(m.result); }
  });
  await send("Runtime.enable");
  await send("Page.enable");
  await send("Log.enable");
  return send;
}

// What the last step left behind, undone: its command, the browser's window and storage, the home folder.
async function fresh({page, send, home}) {
  await page.go("toolkit.html");
  await page.until("fetch('/api/command').then(r => r.json()).then(s => !s.running)", "the last command to end", 60000);
  await send("Page.navigate", {url: "about:blank"});
  await send("Storage.clearDataForOrigin", {origin: page.origin, storageTypes: "local_storage,indexeddb,cache_storage"});
  await send("Emulation.clearDeviceMetricsOverride");
  await send("Emulation.setEmulatedMedia", {features: []});
  for (const name of readdirSync(home)) rmSync(join(home, name), {recursive: true, force: true});
  cpSync(template, home, {recursive: true});
}

// What a step may use. Selectors are CSS; {text: /regex/, in: "css"} finds a visible control by its words.
function driver(worker, origin) {
  const {home, env} = worker, send = (method, params) => worker.send(method, params);
  const page = {
    home, origin,
    async run(expression) {
      const r = await send("Runtime.evaluate", {expression, returnByValue: true, awaitPromise: true});
      if (r.exceptionDetails) throw new Error(r.exceptionDetails.exception?.description?.split("\n")[0] || "script error");
      return r.result.value;
    },
    async go(path) {
      page.browsed = true;
      await send("Page.navigate", {url: `${origin}/${path}`});
      await sleep(300);
      await page.until("document.readyState === 'complete'", "the page to load");
      await sleep(500);
    },
    async reload() { await send("Page.reload"); await sleep(1200); },
    async until(expression, what, ms = 8000) {
      const end = Date.now() + ms;
      for (;;) {
        try { if (await page.run(`Boolean(${expression})`)) return; } catch (e) { /* between pages */ }
        if (Date.now() > end) throw new Error(`timed out waiting for ${what}`);
        await sleep(150);
      }
    },
    async expect(expression, what) {
      try { await page.until(expression, what, 4000); } catch (e) { throw new Error(`expected ${what}`); }
    },
    js: target => typeof target === "string" ? `[...document.querySelectorAll(${JSON.stringify(target)})]`
      : `[...document.querySelectorAll(${JSON.stringify((target.in ? target.in + " " : "") + "button,a,[role=tab],[role^=menuitem],summary,label,input[type=button]")})]
         .filter(e => ${target.text}.test((e.getAttribute("aria-label") || e.innerText || e.value || e.title || "").replace(/\\s+/g, " ").trim()))`,
    visible: target => `${page.js(target)}.filter(e => e.getClientRects().length && e.checkVisibility({visibilityProperty: true}))`,
    async has(target) { return page.run(`${page.visible(target)}.length > 0`); },
    async point(target, nth = 0) {
      const found = `${page.visible(target)}[${nth}]`;
      const name = typeof target === "string" ? target : String(target.text);
      await page.until(found, name);
      await page.run(`${found}.scrollIntoView({block: "center", inline: "center", behavior: "instant"})`);
      await sleep(250);
      const at = await page.run(`(() => { const e = ${found}, r = e.getBoundingClientRect(), x = r.x + r.width / 2, y = r.y + r.height / 2;
        const top = document.elementFromPoint(x, y);
        return {x, y, off: x < 0 || y < 0 || x > innerWidth || y > innerHeight,
          covered: top && !(e === top || e.contains(top) || top.contains(e) || (e.labels && [...e.labels].some(l => l.contains(top))))
            ? (top.id ? "#" + top.id : top.tagName.toLowerCase() + "." + top.className) : ""}; })()`);
      if (at.off) throw new Error(`${name} is outside the window`);
      if (at.covered) throw new Error(`${name} is covered by ${at.covered}, so a real click would miss it`);
      return at;
    },
    async click(target, nth = 0) {
      const {x, y} = await page.point(target, nth);
      // no mouseMoved first: headless Chrome holds it until it draws a frame, which can take 15 s
      for (const type of ["mousePressed", "mouseReleased"]) {
        await send("Input.dispatchMouseEvent", {type, x, y, button: "left", clickCount: 1});
      }
      await sleep(450);
    },
    async type(target, text) {
      await page.click(target);
      await page.run("document.activeElement.select && document.activeElement.select()");
      await send("Input.insertText", {text});
      await sleep(400);
    },
    async key(key) {
      const code = {Escape: 27, Enter: 13, Tab: 9, ArrowRight: 39, ArrowLeft: 37}[key];
      const text = key.length === 1 ? key : key === "Enter" ? "\r" : undefined;
      await send("Input.dispatchKeyEvent", {type: text ? "keyDown" : "rawKeyDown", key, text, windowsVirtualKeyCode: code || key.toUpperCase().charCodeAt(0)});
      await send("Input.dispatchKeyEvent", {type: "keyUp", key});
      await sleep(350);
    },
    async choose(selector, value) {  // a native select behind the page's own dropdown
      await page.run(`(() => { const s = document.querySelector(${JSON.stringify(selector)}); s.value = ${JSON.stringify(value)};
        s.dispatchEvent(new Event("input", {bubbles: true})); s.dispatchEvent(new Event("change", {bubbles: true})); })()`);
      await sleep(500);
    },
    async size(width, height) {
      await send("Emulation.setDeviceMetricsOverride", {width, height, deviceScaleFactor: 1, mobile: false});
      await sleep(500);
    },
    send,
    async media(features) { await send("Emulation.setEmulatedMedia", {features}); },
    file: path => readFileSync(join(home, path), "utf8"),
    exists: path => existsSync(join(home, path)),
    async cli(...args) {  // not the sync kind: that would stop the other workers
      let got;
      try {
        got = {code: 0, out: (await promisify(execFile)("uv", ["run", "--quiet", ...args], {cwd: ROOT, env})).stdout};
      } catch (e) {
        got = {code: e.code, out: `${e.stdout || ""}${e.stderr || ""}`};
      }
      page.ran.push(`$ uv run ${args.join(" ")}\n${got.out}exit ${got.code}`);
      return got;
    },
    check(truth, what) { if (!truth) throw new Error(what); },
  };
  return page;
}

const wanted = STEPS.filter(([id]) => !ONLY.length || ONLY.some(o => id.startsWith(o)));
const queue = [...wanted];
if (SHUFFLE) {  // a repeatable order, so a failure can be run again
  let seed = SHUFFLE;
  for (let i = queue.length - 1; i > 0; i--) {
    seed = (seed * 48271) % 2147483647;
    const j = seed % (i + 1);
    [queue[i], queue[j]] = [queue[j], queue[i]];
  }
}

async function step(worker, [id, title, action]) {
  const {page, send} = worker;
  let error = "", timer;
  try {
    await fresh(worker);
    worker.problems = [];
    Object.assign(page, {browsed: false, ran: []});
    await Promise.race([action(page), new Promise((_, fail) => { timer = setTimeout(() => fail(new Error("the step took over 2 minutes")), 120000); })]);
  } catch (e) { error = e.message; }
  clearTimeout(timer);
  const shot = `shots/${id.replace("#", "-")}.png`;
  try {
    if (!page.browsed && page.ran.length) {  // a command-line step: show what it printed, not a page
      await send("Page.navigate", {url: "about:blank"});
      await sleep(300);
      await page.run(`document.body.style.cssText = "white-space:pre-wrap;font:13px monospace;margin:0;padding:20px;background:#fff;color:#111";
        document.body.textContent = ${JSON.stringify(page.ran.join("\n\n"))}`);
    }
    writeFileSync(join(OUT, shot), Buffer.from((await send("Page.captureScreenshot", {format: "png"})).data, "base64"));
  } catch (e) { error ||= `no screenshot: ${e.message}`; }
  const status = error ? "FAIL" : worker.problems.length ? "errors" : "ok";
  const result = {id, title, status, error, problems: [...new Set(worker.problems)], shot};
  console.log([`${status.padEnd(6)} ${id.padEnd(20)} ${title}`, ...(error ? ["         " + error] : []),
    ...result.problems.map(p => "         console: " + p)].join("\n"));
  return result;
}

const results = [], workers = [], began = Date.now();
// The servers are in their own process groups, so stopping this script would leave them running.
const stop = () => {
  for (const {chrome, server} of workers) {
    chrome.kill();
    try { process.kill(-server.pid); } catch (e) { /* already gone */ }
  }
};
for (const signal of ["SIGINT", "SIGTERM", "SIGHUP"]) process.on(signal, () => { stop(); process.exit(130); });
try {
  await Promise.all(Array.from({length: Math.min(JOBS, wanted.length)}, async (_, n) => {
    const worker = await start(n);
    while (queue.length) results.push(await step(worker, queue.shift()));
  }));
} finally {
  await Promise.all(workers.map(async ({chrome, server}) => {
    await new Promise(done => { chrome.once("exit", done); chrome.kill(); setTimeout(done, 5000); });  // it writes its profile as it goes
    try { process.kill(-server.pid); } catch (e) { /* already gone */ }
  }));
  const order = wanted.map(([id]) => id);
  results.sort((a, b) => order.indexOf(a.id) - order.indexOf(b.id));
  const esc = s => String(s).replace(/[&<>"]/g, c => ({"&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;"})[c]);
  const bad = results.filter(r => r.status !== "ok");
  writeFileSync(join(OUT, "report.json"), JSON.stringify(results, null, 1));
  writeFileSync(join(OUT, "report.html"), `<!doctype html><meta charset="utf-8"><title>Walkthrough</title>
<style>body{font:15px/1.5 system-ui;max-width:900px;margin:2rem auto;padding:0 1rem}img{max-width:100%;border:1px solid #ccc}
.FAIL,.errors{color:#b00}h2{font-size:1rem;margin-top:2.5rem}</style>
<h1>Walkthrough: ${results.length - bad.length} of ${results.length} steps clean</h1>
<ul>${bad.map(r => `<li><a href="#${r.id}">${esc(r.id)}</a> ${esc(r.title)}: ${esc(r.error || r.problems[0])}</li>`).join("")}</ul>
${results.map(r => `<h2 id="${r.id}" class="${r.status}">${r.status} · ${esc(r.id)} · ${esc(r.title)}</h2>
<p class="FAIL">${esc([r.error, ...r.problems].filter(Boolean).join(" · "))}</p><img loading="lazy" src="${r.shot}">`).join("")}`);
  console.log(`\n${results.length - bad.length} of ${results.length} steps clean in ${Math.round((Date.now() - began) / 1000)} s (${JOBS} at once). Report: ${join(OUT, "report.html")}`);
  try { rmSync(work, {recursive: true, force: true, maxRetries: 5, retryDelay: 200}); } catch (e) { console.log(`left ${work} behind`); }
  // exit by hand: a Chrome helper can hold our pipes open for minutes after the last step
  process.stdout.write("", () => process.exit(bad.length ? 1 : 0));
}
