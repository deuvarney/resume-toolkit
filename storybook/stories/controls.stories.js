// The controls of controls.js (window.RTKUI), used by the document editor and Prepare.
export default {title: "Controls"};

const UI = () => window.RTKUI;

// a control with a line under it showing the value it reported
function shown(make, width = "26rem") {
  const box = UI().el("div", {style: "display:flex;flex-direction:column;gap:12px;max-width:" + width + ";min-height:320px"});
  const out = UI().el("output", {class: "t-muted", "aria-live": "polite"}, "Change it to see its value.");
  box.append(make((value) => { out.textContent = "Value: " + JSON.stringify(value); }), out);
  return box;
}

export const Dropdown = () => shown((say) => {
  const select = UI().el("select", {"aria-label": "Rules"}, [
    UI().el("option", {value: "", title: "The toolkit's own limits and look"}, "No rules chosen"),
    UI().el("option", {value: "one-page", title: "One page, 5/4/2 bullets"}, "Classic one page"),
    UI().el("option", {value: "two-page", title: "Room for more positions"}, "Senior two page")
  ]);
  select.addEventListener("change", () => say(select.value));
  const field = UI().el("div", {class: "rk-field"}, [UI().el("span", {}, "Rules"), select]);
  UI().select(select);
  return field;
});

export const Chips = () => shown((onChange) => UI().chips({label: "Words to avoid", values: ["robust"], suggestions: ["elegant", "seamlessly", "diverse"], placeholder: "Pick or type, then Enter", onChange}));
export const Combo = () => shown((onChange) => UI().combo({label: "Font", value: "", suggestions: ["Avenir Next", "Georgia", "Arial"], placeholder: "Not set", onChange}));
export const Stepper = () => shown((onChange) => UI().stepper({label: "Pages", value: 1, min: 1, max: 6, onChange}));
export const Positions = () => shown((onChange) => UI().positions({label: "Bullets per position", values: [5, 4, 2], min: 0, max: 20, step: 1, start: 3, onChange}), "40rem");
export const Slider = () => shown((onChange) => UI().slider({label: "Line height", min: 1, max: 2, step: 0.05, fallback: 1.17, unit: "", onChange}));
export const Switch = () => shown((onChange) => UI().toggle({label: "Dates in capitals", value: true, onChange}));
export const Segmented = () => shown((onChange) => UI().segmented({label: "Columns", value: "one", choices: [["one", "One"], ["skills-right", "Skills right"], ["skills-left", "Skills left"]], onChange}));
export const Color = () => shown((onChange) => UI().color({label: "Accent color", value: "#4a7fe0", swatches: [["#4a7fe0", "Blue"], ["#0f6b5c", "Teal"], ["#c2410c", "Rust"]], onChange}));

export const Dialog = () => shown((say) => {
  const button = UI().el("button", {type: "button", class: "btn primary"}, "Save as new rules…");
  button.addEventListener("click", () => UI().dialog({title: "Save as new rules", text: "Name for the rules", input: "My rules", ok: "Save rules"}).then(say));
  return button;
});

export const Panel = () => UI().el("section", {class: "rk-panel", style: "max-width:22rem"}, [
  UI().el("h3", {}, "Preview with rules"),
  UI().el("p", {class: "rk-hint"}, "A tinted box that sets a group of choices apart.")
]);
