/* Small helpers shared by every page. */
import { GLOSSARY } from "./glossary.js";

export const $ = (selector, root = document) => root.querySelector(selector);
export const $$ = (selector, root = document) => [...root.querySelectorAll(selector)];

/* Build an element. Text always goes in as text, never as HTML, so no data can sneak in code. */
export function h(tag, props = {}, ...children) {
  const node = document.createElement(tag);
  for (const [key, value] of Object.entries(props ?? {})) {
    if (value === undefined || value === null || value === false) continue;
    if (key.startsWith("on")) node.addEventListener(key.slice(2), value);
    else node.setAttribute(key, value === true ? "" : value);
  }
  node.append(...children.flat(Infinity).filter((c) => c !== null && c !== undefined && c !== false));
  return node;
}

export async function load(name) {
  const answer = await fetch(new URL(`../data/${name}`, import.meta.url));
  if (!answer.ok) throw new Error(`Could not load ${name}`);
  return answer.json();
}

export const dollars = (price) => (price ? "$".repeat(price) : "not mentioned");
export const plural = (count, one, many = one + "s") => `${count} ${count === 1 ? one : many}`;
export const calm = matchMedia("(prefers-reduced-motion: reduce)").matches;

/* -- the program behind the practice desk ------------------------------------------------------ */

const base = (window.API_BASE || "").replace(/\/$/, "");

function visitorCode() {
  /* A random code so your practice copy stays yours. It says nothing about you. */
  let code = null;
  try { code = localStorage.getItem("visitor"); } catch { /* private window */ }
  if (!code || !/^[A-Za-z0-9-]{16,64}$/.test(code)) {
    code = Array.from(crypto.getRandomValues(new Uint8Array(16)), (b) => b.toString(16).padStart(2, "0")).join("");
    try { localStorage.setItem("visitor", code); } catch { /* it will last as long as this page */ }
  }
  visitorCode = () => code;
  return code;
}

/* The free server falls asleep when nobody uses it, and waking up can take a minute. Until then it may
   not answer at all, or only with an error, so keep knocking for a while. */
async function knock(patience) {
  const start = Date.now();
  for (let pause = 3000; Date.now() - start < patience; pause += 2000) {
    const health = await fetch(`${base}/api/health`, { signal: AbortSignal.timeout(90000) })
      .then((answer) => (answer.ok ? answer.json() : null)).catch(() => null);
    if (health) return health;
    await new Promise((done) => setTimeout(done, pause));
  }
  return null;
}
export const awake = knock(150000); /* every page knocks, so the desk is ready when somebody gets there */

/* `changes` marks requests that alter the visitor's copy. Those are never sent twice. */
export async function api(path, { method = "GET", body, changes = false, again = true } = {}) {
  let answer;
  try {
    answer = await fetch(`${base}/api/${path}`, {
      method,
      headers: { "X-Visitor": visitorCode(), ...(body ? { "Content-Type": "application/json" } : {}) },
      body: body && JSON.stringify(body),
      signal: AbortSignal.timeout(90000),
    });
  } catch {
    if (again && await knock(100000)) {
      if (!changes) return api(path, { method, body, again: false });
      throw Object.assign(new Error("The practice desk had to be woken up first. Please try once more."), { woken: true });
    }
    throw new Error("The practice desk did not answer. Please check your connection and try again.");
  }
  const content = await answer.json().catch(() => null);
  if (!answer.ok) throw new Error(content?.error || "The practice desk could not handle that. Please try again.");
  return content;
}

/* -- underlined words with a plain-English meaning ---------------------------------------------- */

const bubble = h("div", { class: "meaning", popover: "auto", role: "note" });
document.body.append(bubble);
document.addEventListener("click", (event) => {
  const word = event.target.closest(".term");
  if (!word) return;
  const entry = GLOSSARY.find((g) => g.key === word.dataset.term);
  if (!entry || !bubble.showPopover) return;
  bubble.replaceChildren(h("b", {}, entry.word), entry.meaning);
  bubble.showPopover();
  const at = word.getBoundingClientRect(), size = bubble.getBoundingClientRect();
  bubble.style.left = `${Math.max(16, Math.min(at.left, innerWidth - size.width - 16))}px`;
  bubble.style.top = `${at.bottom + size.height + 12 > innerHeight ? at.top - size.height - 8 : at.bottom + 8}px`;
});
addEventListener("scroll", () => bubble.matches?.(":popover-open") && bubble.hidePopover(), { passive: true });
