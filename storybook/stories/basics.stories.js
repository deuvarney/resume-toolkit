// The shared stylesheet's colors, type and buttons (shared.css, used by every page).
export default {title: "Basics"};

const make = (html) => {
  const box = document.createElement("div");
  box.innerHTML = html;  // fixed text written here, nothing from outside
  return box;
};

export const Colors = () => make(
  '<div style="display:grid;grid-template-columns:repeat(auto-fill,minmax(150px,1fr));gap:12px">' +
  ["bg", "card", "raise", "ink", "muted", "line", "line-strong", "accent", "accent-soft", "good", "good-soft", "warn", "warn-soft", "bad", "bad-soft"]
    .map((n) => `<figure style="margin:0"><div style="height:56px;border-radius:10px;border:1px solid var(--line);background:var(--${n})"></div><figcaption class="t-muted">--${n}</figcaption></figure>`)
    .join("") +
  "</div>");

export const Buttons = () => make(
  '<div style="display:flex;flex-wrap:wrap;gap:12px;align-items:center">' +
  ['btn', 'btn primary', 'btn quiet', 'btn danger', 'btn sm'].map((c) => `<button type="button" class="${c}">${c}</button>`).join("") +
  '<button type="button" class="btn" disabled>disabled</button></div>');

export const Type = () => make('<h1 style="font-size:var(--fs-title)">Title</h1><h2 style="font-size:var(--fs-h2)">Section</h2><h3 style="font-size:var(--fs-h3)">Heading</h3><p>Body text.</p><p class="t-muted">Muted text.</p>');
