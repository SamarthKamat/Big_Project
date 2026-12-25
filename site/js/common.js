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

export async function api(path, { method = "GET", body, wait = 90000 } = {}) {
  let answer;
  try {
    answer = await fetch(`${base}/api/${path}`, {
      method,
      headers: { "X-Visitor": visitorCode(), ...(body ? { "Content-Type": "application/json" } : {}) },
      body: body && JSON.stringify(body),
      signal: AbortSignal.timeout(wait),
    });
  } catch {
    throw new Error("The practice desk did not answer. Please check your connection and try again.");
  }
  const content = await answer.json().catch(() => null);
  if (!answer.ok) throw new Error(content?.error || "The practice desk could not handle that. Please try again.");
  return content;
}

/* The free server falls asleep when nobody uses it. A gentle knock on every page wakes it early. */
export const awake = fetch(`${base}/api/health`, { signal: AbortSignal.timeout(120000) })
  .then((answer) => (answer.ok ? answer.json() : null))
  .catch(() => null);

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
