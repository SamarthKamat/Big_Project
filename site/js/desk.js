import { $, $$, api, awake, dollars, h, plural } from "./common.js";
import { asText, evidenceView, FIELDS } from "./evidence.js";
import { matches } from "./questions.js";
import { SAMPLES } from "./samples.js";

const words = $("#words"), result = $("#result"), readButton = $("#read"), sure = $("#sure"), edit = $("#edit");
let desk = { restaurants: [], changes: [] };

/* -- waking the program behind the desk ----------------------------------------------------------- */

const slow = setTimeout(() => { $("#status-words").textContent = "Your desk is waking up. This can take a minute."; }, 2500);
awake.then(async (health) => {
  clearTimeout(slow);
  $("#status .spinner").remove();
  if (!health) {
    $("#status-words").textContent = "The practice desk is not answering. Please try again in a few minutes.";
    return;
  }
  $("#status-words").replaceChildren(...(health.uses_ai
    ? [`Ready. An AI fills in the form here: ${health.reader}.`]
    : ["Ready. A simple reader without AI fills in the form here. ", h("a", { href: "guide.html#desk-ai" }, "Why?")]));
  readButton.disabled = false;
  await guarded(async () => take(await api("desk")));
});

/* Do something with the desk. If it fails, say why, next to where the visitor is looking. */
async function guarded(work, say = (text) => { $("#copy-count").textContent = text; }) {
  try { await work(); } catch (problem) {
    if (problem.woken) await api("desk").then(take, () => {}); /* it may have started with a fresh copy */
    say(problem.message);
  }
}
const warn = (text) => { $(".trouble", result)?.remove(); result.append(h("p", { class: "warning trouble" }, text)); };

/* -- are you sure? -------------------------------------------------------------------------------- */

const yesButton = $("#sure-yes");
const settled = () => new Promise((done) => requestAnimationFrame(() => requestAnimationFrame(done))); /* the page has been drawn anew */
let onYes, busy = false;

/* `work` is what a yes sets in motion, `place` is where the outcome can be read. */
function ask(title, body, yes, work, { danger = false, say, place = $("#copy-count") } = {}) {
  if (busy) return;
  const pressed = document.activeElement;
  $("#sure-title").textContent = title;
  $("#sure-body").replaceChildren(...body);
  yesButton.textContent = yes;
  yesButton.classList.toggle("danger", danger);
  onYes = async () => {
    await guarded(work, say);
    await settled();
    place.scrollIntoView({ block: "nearest" });
    sure.close();
    if (!pressed.isConnected || pressed.disabled) place.focus({ preventScroll: true }); /* keyboards continue there */
  };
  sure.showModal();
}

/* After a yes, the question stays open until the desk has answered. So nothing else can be pressed in between. */
$("form", sure).addEventListener("submit", async (event) => {
  if (!busy && event.submitter?.value !== "yes") return; /* Cancel closes the question */
  event.preventDefault();
  if (busy) return;
  hold(true);
  yesButton.textContent = "One moment";
  const slow = setTimeout(() => { yesButton.textContent = "The desk is waking up. This can take a minute."; }, 3000);
  await onYes();
  clearTimeout(slow);
  hold(false);
});
sure.addEventListener("cancel", (event) => { if (busy) event.preventDefault(); });

function hold(on) {
  busy = on;
  for (const button of $$("button", sure)) button.setAttribute("aria-disabled", String(on));
}

/* -- describe, read, save ------------------------------------------------------------------------- */

words.value = SAMPLES[0].text;
$("#samples").append(...SAMPLES.map((sample) => h("button", { type: "button", class: "chip", onclick: () => { words.value = sample.text; words.focus(); } }, sample.name)));

$("#describe").addEventListener("submit", async (event) => {
  event.preventDefault();
  const text = words.value.replace(/\s+/g, " ").trim();
  if (!text) return;
  readButton.disabled = true;
  readButton.textContent = "Reading";
  await guarded(async () => showCard(text, await api("read", { method: "POST", body: { description: text } })), (problem) => { result.replaceChildren(); warn(problem); });
  readButton.disabled = false;
  readButton.textContent = "Fill in the form";
});

const HELPERS = { reader: "The reader filled in the form", trimmer: "Extra words around the form were trimmed", fixer: "The fixer repaired it", "fact-checker": "The fact-checker compared the card with your text" };

function showCard(text, entry) {
  let card = entry.card;
  const findings = Object.fromEntries(Object.entries(entry.findings).map(([field, found]) => [field, [found].flat().map((f) => [f.status, f.spans])]));
  const save = h("button", { class: "button", type: "button", onclick: () => add(card) }, "Save to my copy");
  const change = h("button", { class: "button quiet", type: "button", onclick: async () => { const next = await editCard("Change the card", card); if (next) add(next); } }, "Change something first");
  const steps = entry.steps.filter((s) => s.problems.length || s.role !== "reader");
  result.replaceChildren(
    h("h2", {}, "This is what the computer understood"),
    h("p", { class: "lead" }, "Point at or tap a line on the card to see where it came from. Boxes that your description does not mention stay empty instead of being guessed."),
    evidenceView({ text, card, findings, top: ["Not saved yet", entry.reader] }),
    entry.check.length > 0 && h("p", { class: "warning" }, h("b", {}, "Please check: "), `${entry.check.join(", ")}. These words were not found in your text.`) || "",
    steps.length > 0 && h("ul", { class: "plain steps" }, steps.map((s) => h("li", {}, `${HELPERS[s.role] ?? s.role}. ${s.problems.join(" ")}`))) || "",
    entry.note && h("p", { class: "warning" }, entry.note) || "",
    h("p", { class: "buttons" }, save, change));
  result.scrollIntoView({ block: "start" });
}

function add(card) {
  ask(`Add ${card.name}?`, [h("p", {}, "It will be saved in your practice copy of the guide.")], "Yes, add it", async () => {
    const answer = await api("desk/restaurants", { method: "POST", changes: true, body: { card, confirmed: true } });
    result.replaceChildren(h("p", { class: "done" }, h("b", {}, `${answer.saved.name} is in your guide.`), ` It got number ${answer.saved.itemId}. You can find it at the top of the list below.`));
    $("#find").value = "";
    take(answer);
  }, { say: warn, place: result });
}

/* -- your copy ------------------------------------------------------------------------------------ */

const VERB = { add: "added", edit: "edited", delete: "deleted" };

function take(answer) { desk = answer; show(); }

function show() {
  const want = $("#find").value;
  const turn = new Map(desk.changes.map((change, k) => [change.itemId, k])); /* by number, because some restaurants share a name */
  const all = desk.restaurants.map((r) => ({ id: r.itemId, card: r }));
  const found = all.filter((r) => matches(r, { q: want })).sort((a, b) => (turn.get(b.id) ?? -1) - (turn.get(a.id) ?? -1));
  const last = desk.changes.at(-1);
  $("#undo").disabled = !last;
  $("#undo").textContent = last ? `Undo: ${VERB[last.action]} ${last.name}` : "Undo the last change";
  $("#reset").disabled = !last;
  $("#copy-count").textContent = want ? `${plural(found.length, "restaurant")} found in your ${all.length}.` : `${plural(all.length, "restaurant")} in your copy${found.length > 8 ? ". The first 8 are shown" : ""}.`;
  $("#rows").replaceChildren(...found.slice(0, want ? 20 : 8).map(({ card }) => h("li", {},
    h("div", {}, h("b", {}, card.name), turn.has(card.itemId) && [" ", h("span", { class: "tag" }, desk.changes[turn.get(card.itemId)].action === "add" ? "added by you" : "changed by you")],
      h("span", { class: "row-more" }, ["location", "rating", "price_range", "food_style"].map((field) => (field === "rating" && card.rating ? card.rating : asText(field, card[field]))).filter((fact) => fact !== "not mentioned").join(" · "))),
    h("button", { type: "button", class: "button quiet small-button", "aria-label": `Edit ${card.name}`, onclick: () => change(card) }, "Edit"),
    h("button", { type: "button", class: "button quiet small-button", "aria-label": `Delete ${card.name}`, onclick: () => remove(card) }, "Delete"))));
}
$("#find").addEventListener("input", show);

async function change(card) {
  const next = await editCard(`Edit ${card.name}`, card);
  if (!next) return;
  const lines = FIELDS.filter(([field]) => asText(field, card[field]) !== asText(field, next[field]));
  if (!lines.length) return;
  const list = h("ul", { class: "plain" }, lines.map(([field, name]) => h("li", {}, h("b", {}, `${name}: `), h("s", {}, asText(field, card[field])), ` ${asText(field, next[field])}`)));
  ask(`Change ${card.name}?`, [list], "Yes, change it",
    async () => take(await api(`desk/restaurants/${card.itemId}`, { method: "PUT", changes: true, body: { card: next, confirmed: true } })));
}

function remove(card) {
  const body = [h("p", {}, `${card.location}, rated ${card.rating ?? "not yet"}. It disappears from your practice copy, and you can undo this.`)];
  ask(`Delete ${card.name}?`, body, "Yes, delete it",
    async () => take(await api(`desk/restaurants/${card.itemId}?confirmed=true`, { method: "DELETE", changes: true })), { danger: true });
}

$("#undo").addEventListener("click", () => {
  const last = desk.changes.at(-1);
  ask("Take back the last change?", [h("p", {}, `You ${VERB[last.action]} ${last.name}.`)], "Yes, take it back",
    async () => take(await api("desk/undo", { method: "POST", changes: true, body: { confirmed: true } })));
});
$("#reset").addEventListener("click", () => {
  ask("Start over?", [h("p", {}, "All your changes are thrown away and you get a fresh copy of the 210 restaurants.")], "Yes, start over",
    async () => take(await api("desk/reset", { method: "POST" })), { danger: true });
});

/* -- editing a card by hand ------------------------------------------------------------------------ */

const LISTS = ["signatures", "shortcomings"];

function editCard(title, card) {
  $("#edit-title").textContent = title;
  $("#edit-problem").textContent = "";
  $("#edit-fields").replaceChildren(...FIELDS.map(([field, name]) => {
    const value = card[field], id = `edit-${field}`;
    let input;
    if (field === "price_range") {
      input = h("select", { class: "field", id, name: field }, h("option", { value: "" }, "not mentioned"), [1, 2, 3, 4, 5].map((n) => h("option", { value: n, selected: n === value }, dollars(n))));
    } else if (LISTS.includes(field)) {
      input = h("textarea", { class: "field", id, name: field, rows: 3 });
      input.value = value.join("\n");
    } else {
      input = h("input", { class: "field", id, name: field, ...(field === "rating" ? { type: "number", min: 0, max: 5, step: 0.1 } : { required: field !== "vibe" }) });
      input.value = value ?? "";
    }
    return h("label", { for: id }, LISTS.includes(field) ? `${name} (one per line)` : name, input);
  }));
  edit.returnValue = "";
  edit.showModal();
  return new Promise((done) => edit.addEventListener("close", () => {
    if (edit.returnValue !== "save") return done(null);
    const typed = new FormData($("#edit-form")), next = {};
    for (const [field] of FIELDS) {
      const text = String(typed.get(field) ?? "").trim();
      if (LISTS.includes(field)) next[field] = text.split("\n").map((line) => line.trim()).filter(Boolean);
      else if (field === "rating" || field === "price_range") next[field] = text ? Number(text) : null;
      else next[field] = text || (field === "vibe" ? null : "");
    }
    done(next);
  }, { once: true }));
}
$("#edit-cancel").addEventListener("click", () => edit.close(""));
