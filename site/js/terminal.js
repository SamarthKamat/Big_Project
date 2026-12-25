/* A window onto the real command-line program. Each time you press Enter the page sends everything
   typed so far, and the program picks up exactly where it left off. */
import { $, api, awake, h } from "./common.js";
import { SAMPLES } from "./samples.js";

const screen = $("#screen"), form = $("#type-line"), line = $("#line"), question = $("#question"), box = $("#screen-box");
let typed = [], session = 0;

/* Lines drawn with === or --- end at the edge of the window instead of wrapping. */
const show = (text) => screen.replaceChildren(...text.split(/^([=-]{8,})$/m).map((part, i) => i % 2 ? h("span", { class: "rule" }, part) : part));

const DEMOS = [
  { name: "Watch: add a restaurant", keys: ["4", SAMPLES[0].text, "", "yes"] },
  { name: "Watch: delete one, then take it back", keys: ["6", "Mar de Cortez", "yes", "7", "yes"] },
  { name: "Watch: change your mind", keys: ["6", "Iron & Embers", "no"] },
  { name: "Watch: search", keys: ["3", "tacos Santa Monica"] },
];

async function run() {
  const mine = ++session;
  form.classList.add("busy");
  try {
    const answer = await api("terminal", { method: "POST", body: { typed } });
    if (mine !== session) return false;
    show(answer.finished ? `${answer.screen}\n\n(The program has ended. Start it again below.)` : answer.screen);
    question.textContent = answer.question;
    form.hidden = answer.finished;
  } catch (problem) {
    if (mine === session) screen.append(`\n\n${problem.message}`);
    typed.pop();
    return false;
  } finally {
    if (mine === session) form.classList.remove("busy");
  }
  box.scrollTop = box.scrollHeight;
  return true;
}

form.addEventListener("submit", async (event) => {
  event.preventDefault();
  if (form.classList.contains("busy")) return;
  typed.push(line.value);
  line.value = "";
  await run();
  line.focus({ preventScroll: true });
});
box.addEventListener("click", () => getSelection().isCollapsed && line.focus({ preventScroll: true }));
$("#again").addEventListener("click", () => { typed = []; run(); });

const pause = (ms) => new Promise((done) => setTimeout(done, ms));
async function demonstrate(keys) {
  typed = [];
  if (!await run()) return;
  for (const key of keys) {
    const mine = session, shown = key.length > 60 ? [key] : [...key].map((_, i) => key.slice(0, i + 1));
    await pause(900);
    for (const part of shown) {
      if (mine !== session) return;
      line.value = part;
      await pause(55);
    }
    await pause(500);
    if (mine !== session) return;
    line.value = "";
    typed.push(key);
    if (!await run()) return;
  }
}
$("#demos").append(...DEMOS.map((demo) => h("button", { type: "button", class: "chip", onclick: () => demonstrate(demo.keys) }, demo.name)));

screen.textContent = "Waking up the program...";
awake.then((health) => { health ? run() : (screen.textContent = "The program is not answering right now. Please try again in a few minutes."); });
