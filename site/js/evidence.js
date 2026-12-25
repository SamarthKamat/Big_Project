/* The heart of the site: a typed description beside its index card, with every fact on the card
   highlighted where it was found in the text. */
import { $$, dollars, h } from "./common.js";

export const FIELDS = [
  ["name", "Name"], ["location", "Where it is"], ["type", "Kind of place"], ["food_style", "Food"],
  ["rating", "Rating"], ["price_range", "Price"], ["signatures", "Famous for"], ["vibe", "Mood"],
  ["environment", "Setting"], ["shortcomings", "Complaints"],
];

const spansOf = (found = []) => found.flatMap(([, spans]) => spans);

/* Cut the text wherever a highlight starts or ends, and remember which boxes each piece belongs to. */
export function highlight(text, findings) {
  const cuts = new Set([0, text.length]);
  for (const [field] of FIELDS) for (const [a, b] of spansOf(findings[field])) cuts.add(a).add(b);
  const edges = [...cuts].sort((a, b) => a - b);
  return edges.slice(0, -1).map((start, i) => {
    const piece = text.slice(start, edges[i + 1]);
    const owners = FIELDS.map(([f]) => f).filter((f) => spansOf(findings[f]).some(([a, b]) => a <= start && start < b));
    if (!owners.length) return piece;
    const mark = h("mark", { "data-f": owners[0], "data-all": owners.join(" "), class: owners[1] && "two" }, piece);
    if (owners[1]) mark.style.setProperty("--c2", `var(--${owners[1]})`);
    return mark;
  });
}

export function asText(field, value) {
  if (Array.isArray(value)) return value.length ? value.join(", ") : "none mentioned";
  if (value === null || value === undefined || value === "") return "not mentioned";
  if (field === "rating") return `${value} out of 5`;
  if (field === "price_range") return dollars(value);
  return String(value);
}

function noteFor(field, label, findings, corrected) {
  const fix = corrected.find((c) => c.field === field);
  if (fix?.again) return `The AI first wrote "${asText(field, fix.ai)}", which is not in the text. It was sent back to read again.`;
  if (fix) return `The AI wrote ${asText(field, fix.ai)}. The fact-checker corrected it from the text.`;
  if ((findings[field] ?? []).some(([status]) => status === "missing")) return "Not found in the text, so worth a second look.";
  return "";
}

export function indexCard({ card, findings = {}, corrected = [], top = [] }) {
  return h("div", { class: "index-card lifted" },
    h("p", { class: "card-top" }, ...top.map((t) => h("span", {}, t))),
    h("dl", {}, FIELDS.map(([field, label]) => {
      const text = asText(field, card[field]), note = noteFor(field, label, findings, corrected);
      const empty = /^(not|none) mentioned$/.test(text);
      const row = h("div", { "data-f": field, class: spansOf(findings[field]).length && "pick" },
        h("dt", {}, label), h("dd", { class: empty && "empty" }, text, note && h("span", { class: "note" }, note)));
      if (row.classList.contains("pick")) {
        row.tabIndex = 0;
        row.setAttribute("role", "button");
        row.setAttribute("aria-label", `${label}: ${text}. Show where this was found.`);
      }
      return row;
    })));
}

/* Point at, tap or tab to a row on the card and only its words stay lit in the text. */
export function linkCardToText(root) {
  let locked = null;
  const show = (field) => {
    root.classList.toggle("picking", Boolean(field));
    if (field) root.style.setProperty("--picked", `var(--${field})`);
    for (const mark of $$("mark", root)) mark.classList.toggle("on", Boolean(field) && mark.dataset.all.split(" ").includes(field));
    for (const row of $$("dl > div", root)) row.classList.toggle("picked", row.dataset.f === field);
  };
  const rowOf = (event) => event.target.closest?.("dl > div.pick");
  const toggle = (row) => { locked = locked === row.dataset.f ? null : row.dataset.f; show(locked); };
  root.addEventListener("pointerover", (e) => e.pointerType === "mouse" && show(rowOf(e)?.dataset.f ?? locked));
  root.addEventListener("pointerleave", () => show(locked));
  root.addEventListener("click", (e) => rowOf(e) && toggle(rowOf(e)));
  root.addEventListener("keydown", (e) => {
    if (rowOf(e) && (e.key === "Enter" || e.key === " ")) { e.preventDefault(); toggle(rowOf(e)); }
  });
}

export function evidenceView({ text, card, findings, corrected, top }) {
  const root = h("div", { class: "evidence" },
    h("div", { class: "evidence-text" }, h("p", { class: "sheet lifted" }, highlight(text, findings))),
    indexCard({ card, findings, corrected, top }));
  linkCardToText(root);
  return root;
}
