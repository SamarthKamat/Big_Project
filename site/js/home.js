import { $, $$, calm, dollars, h, load, plural } from "./common.js";
import { linkCardToText } from "./evidence.js";
import { drawMap } from "./map.js";
import { asLink, byRating, matches, QUESTIONS } from "./questions.js";

/* -- the opening example ------------------------------------------------------------------------ */

const desk = $("#desk"), pen = $(".pen", desk);
linkCardToText(desk);

/* The highlighter pen follows the swipes: it travels to each phrase, then along it. */
function movePen() {
  if (getComputedStyle(pen).position !== "absolute") return;
  const area = desk.getBoundingClientRect();
  const stops = $$("mark", desk).map((mark) => {
    const lines = [...mark.getClientRects()], first = lines[0], last = lines.at(-1);
    return { i: Number(mark.style.getPropertyValue("--i")), from: [first.left - area.left, first.bottom - area.top - 6], to: [last.right - area.left, last.bottom - area.top - 6] };
  }).sort((a, b) => a.i - b.i);
  const total = stops.length * 360 + 1100, at = ([x, y]) => `translate(${x}px, ${y - 20}px) rotate(38deg)`;
  const frames = [{ offset: 0, opacity: 0, transform: `translate(${area.width * 0.4}px, ${area.height}px) rotate(38deg)` }];
  for (const stop of stops) {
    const start = stop.i * 360 + 350;
    frames.push({ offset: start / total, opacity: 1, transform: at(stop.from) }, { offset: (start + 250) / total, opacity: 1, transform: at(stop.to) });
  }
  frames.push({ offset: 1, opacity: 0, transform: `translate(${area.width * 0.55}px, ${area.height + 60}px) rotate(38deg)` });
  pen.animate(frames, { duration: total, easing: "linear" });
}
function play() {
  desk.classList.remove("play");
  void desk.offsetWidth; /* lets the browser start the animation afresh */
  desk.classList.add("play");
  movePen();
}
$("#replay").hidden = calm;
$("#replay").addEventListener("click", play);
if (!calm) document.fonts.ready.then(play);

/* -- questions and the map ---------------------------------------------------------------------- */

const answer = $("#answer"), chips = $("#questions");
load("restaurants.json").then(async (restaurants) => {
  const map = await drawMap($("#map"), restaurants);
  const pick = (question, chip) => {
    $$("button", chips).forEach((b) => b.setAttribute("aria-pressed", String(b === chip)));
    const found = restaurants.filter((r) => matches(r, question.want)).sort(byRating);
    map.light(found.map((r) => r.id));
    answer.replaceChildren(
      h("p", { class: "answer-head" }, `${plural(found.length, "restaurant")} of ${restaurants.length}`),
      h("ul", { class: "answer-list" }, found.slice(0, 5).map((r) => h("li", {}, h("a", { href: `restaurants.html#${r.id}` },
        h("b", {}, r.card.name), h("span", {}, `${r.card.rating} · ${dollars(r.card.price_range)}`),
        h("small", {}, question.want.complaints ? `${r.card.location}: ${r.card.shortcomings.join(", ")}` : `${r.card.location}: ${r.card.signatures.join(", ")}`))))),
      h("p", { class: "answer-more" }, h("a", { href: asLink(question.want) }, found.length > 5 ? `See all ${found.length}` : "Open in the full search")));
  };
  QUESTIONS.forEach((question, i) => {
    const chip = h("button", { type: "button", class: "chip", "aria-pressed": "false", onclick: () => pick(question, chip) }, question.ask);
    chips.append(chip);
    if (i === 0) pick(question, chip);
  });
}).catch(() => { answer.textContent = "The restaurant list could not be loaded. Please refresh the page."; });

/* -- a strip of dishes above the last section ---------------------------------------------------- */

$("#strip").append(...[1, 10, 21, 30, 39, 42, 47, 49, 65, 73, 88, 100].map((id) => h("img", { src: `photos/recipe-${id}.webp`, alt: "", loading: "lazy", width: 720, height: 720 })));
