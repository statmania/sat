// Google sign-in and progress saving for the SAT site. Loaded on every page by auth-include.html.
// The quiz template (_quiz.html) calls window.QUIZ_ON_FINISH(result) when a quiz or mock ends.
import { SUPABASE_URL, SUPABASE_ANON_KEY } from "./sat-config.js";

const BASE = new URL(".", import.meta.url).href;       // site root (this file lives there)
const PENDING = "sat-pending-attempts";
const LETTERS = "ABCDEFGH";
const DOMAINS = {alg: "Algebra", adv: "Advanced Math", psd: "Problem-Solving and Data Analysis", geo: "Geometry and Trigonometry"};

let db = null, user = null;

// ---------- small helpers ----------
const $ = (s, r = document) => r.querySelector(s);
function el(tag, cls, text) { const n = document.createElement(tag); if (cls) n.className = cls; if (text != null) n.textContent = text; return n; }
function pretty(id) { return id.replace(/-/g, " ").replace(/\b\w/g, c => c.toUpperCase()); }
function pageUrl(mode, id) { return BASE + (mode === "mock" ? "mock/" : "quiz/") + id + ".html"; }

let toastTimer;
function toast(msg, actionLabel, action) {
  let t = $("#sat-toast");
  if (!t) { t = el("div"); t.id = "sat-toast"; t.setAttribute("role", "status"); document.body.appendChild(t); }
  t.textContent = msg + " ";
  if (actionLabel) { const b = el("button", "sat-toast-btn", actionLabel); b.onclick = action; t.appendChild(b); }
  t.classList.add("show");
  clearTimeout(toastTimer);
  toastTimer = setTimeout(() => t.classList.remove("show"), actionLabel ? 12000 : 4000);
}

// ---------- pending results (finished while signed out) ----------
function getPending() { try { return JSON.parse(localStorage.getItem(PENDING) || "[]"); } catch { return []; } }
function setPending(list) { try { localStorage.setItem(PENDING, JSON.stringify(list.slice(-5))); } catch {} }

function toRecord(r) {
  if (!r || !r.quizId || !Array.isArray(r.items) || !r.items.length || r.items.some(i => !i.id)) return null;
  return {
    quiz_id: r.quizId, mode: r.mode === "mock" ? "mock" : "quiz", seconds: r.seconds || 0,
    items: r.items.map(i => ({
      id: i.id, module: i.module || 1, correct: !!i.correct, flagged: !!i.flagged,
      answer: i.answer == null ? null : (typeof i.answer === "number" ? LETTERS[i.answer] : String(i.answer))
    }))
  };
}
async function send(rec) {
  const { error } = await db.rpc("save_attempt", { p: rec });
  if (error) throw error;
}
async function flushPending() {
  const list = getPending();
  if (!list.length || !user) return;
  setPending([]);
  let saved = 0;
  for (const rec of list) { try { await send(rec); saved++; } catch (e) { console.error(e); } }
  if (saved) toast(saved === 1 ? "Your result was saved." : saved + " results were saved.");
}

window.QUIZ_ON_FINISH = async function (result) {
  const rec = toRecord(result);
  if (!rec || !db) return;
  if (!user) {
    setPending([...getPending(), rec]);
    toast("Sign in to save this result to your progress.", "Sign in with Google", signIn);
    return;
  }
  try { await send(rec); toast("Result saved to your progress."); }
  catch (e) { console.error(e); toast("Could not save the result. " + (e.message || "")); }
};

// ---------- sign in / out ----------
function signIn() {
  return db.auth.signInWithOAuth({ provider: "google", options: { redirectTo: location.origin + location.pathname } });
}
function signOut() { return db.auth.signOut(); }

function paintNav() {
  let box = $(".sat-auth");
  if (!box) {
    box = el("span", "sat-auth");
    const host = $(".quarto-navbar-tools") || $(".navbar .container-fluid");
    if (!host) return;
    host.insertBefore(box, host.firstChild);
  }
  box.textContent = "";
  // menu entry for small screens (the navbar link is hidden there); see site-nav.css
  document.querySelectorAll(".sat-nav-progress").forEach(n => n.remove());
  const menu = $("#navbarCollapse ul.navbar-nav");
  if (user && menu) {
    const li = el("li", "nav-item sat-nav-progress"), a = el("a", "nav-link"); a.href = BASE + "account.html";
    a.appendChild(el("span", "menu-text", "My progress")); li.appendChild(a); menu.appendChild(li);
  }
  if (!user) {
    const b = el("button", "sat-auth-btn"); b.type = "button"; b.onclick = signIn;
    b.innerHTML = '<i class="fa-brands fa-google" aria-hidden="true"></i> <span class="sat-lbl">Sign in</span>';
    b.title = b.ariaLabel = "Sign in with Google";
    box.appendChild(b);
  } else {
    const a = el("a", "sat-auth-link", "My progress"); a.href = BASE + "account.html";
    const name = (user.user_metadata && (user.user_metadata.full_name || user.user_metadata.name)) || user.email || "";
    const b = el("button", "sat-auth-btn"); b.type = "button"; b.onclick = signOut;
    b.innerHTML = '<i class="fa-solid fa-right-from-bracket" aria-hidden="true"></i> <span class="sat-lbl">Sign out</span>';
    b.title = b.ariaLabel = name ? "Sign out (signed in as " + name + ")" : "Sign out";
    box.appendChild(a); box.appendChild(b);
  }
}

// ---------- quiz list: show what was attempted ----------
async function markListing() {
  const items = document.querySelectorAll(".quarto-listing .listing-title a, .quarto-listing a.no-external");
  if (!items.length || !user) return;
  const { data, error } = await db.from("my_quiz_progress").select("quiz_id,best_score,total,attempts");
  if (error) return console.error(error);
  const by = Object.fromEntries((data || []).map(r => [r.quiz_id, r]));
  items.forEach(a => {
    const id = (a.getAttribute("href") || "").split("/").pop().replace(".html", "");
    const r = by[id];
    if (!r || a.parentElement.querySelector(".sat-done")) return;
    const s = el("span", "sat-done", "✓ best " + r.best_score + "/" + r.total + " · " + r.attempts + (r.attempts === 1 ? " attempt" : " attempts"));
    a.insertAdjacentElement("afterend", s);
  });
}

// ---------- My progress page ----------
async function renderAccount() {
  const box = $("#sat-account");
  if (!box) return;
  box.textContent = "";
  if (!user) {
    box.appendChild(el("p", null, "Sign in with Google to see the quizzes you have attempted and your scores."));
    const b = el("button", "sat-auth-btn big"); b.type = "button"; b.onclick = signIn;
    b.innerHTML = '<i class="fa-brands fa-google" aria-hidden="true"></i> ';
    b.appendChild(document.createTextNode("Sign in with Google"));
    box.appendChild(b);
    return;
  }
  const [prog, recent, items] = await Promise.all([
    db.from("my_quiz_progress").select("*").order("last_attempt", { ascending: false }),
    db.from("attempts").select("id,quiz_id,mode,score,total,seconds,created_at").order("created_at", { ascending: false }).limit(15),
    db.from("attempt_items").select("question_id,correct").limit(5000)
  ]);
  if (prog.error || recent.error || items.error) { box.appendChild(el("p", null, "Could not load your progress. Please try again.")); console.error(prog.error || recent.error || items.error); return; }
  if (!prog.data.length) { box.appendChild(el("p", null, "You have not finished any quiz yet. Try one from the Quizzes page and your results will appear here.")); return; }

  const answered = items.data.length, right = items.data.filter(i => i.correct).length;
  const stats = el("div", "sat-stats");
  [["Quizzes attempted", prog.data.length], ["Attempts", prog.data.reduce((a, r) => a + r.attempts, 0)],
   ["Questions answered", answered], ["Overall accuracy", answered ? Math.round(right / answered * 100) + "%" : "-"]].forEach(([k, v]) => {
    const c = el("div", "sat-stat"); c.appendChild(el("b", null, String(v))); c.appendChild(el("span", null, k)); stats.appendChild(c);
  });
  box.appendChild(stats);

  box.appendChild(el("h3", null, "By content domain"));
  const dom = {};
  items.data.forEach(i => { const d = DOMAINS[i.question_id.slice(0, 3)]; if (!d) return; (dom[d] = dom[d] || [0, 0])[1]++; if (i.correct) dom[d][0]++; });
  const t = el("table", "sat-table");
  Object.entries(dom).forEach(([d, [c, n]]) => {
    const pct = Math.round(c / n * 100), tr = el("tr");
    tr.appendChild(el("td", null, d)); tr.appendChild(el("td", "n", c + " / " + n + " (" + pct + "%)"));
    const bar = el("td"); const m = el("span", "sat-mini"); m.style.width = pct + "%"; bar.appendChild(m); tr.appendChild(bar);
    t.appendChild(tr);
  });
  box.appendChild(t);

  box.appendChild(el("h3", null, "Quizzes and mocks"));
  const q = el("table", "sat-table");
  q.innerHTML = "<tr><th>Title</th><th>Best</th><th>Attempts</th><th>Last</th></tr>";
  prog.data.forEach(r => {
    const tr = el("tr"), td = el("td"), a = el("a", null, pretty(r.quiz_id)); a.href = pageUrl(r.mode, r.quiz_id);
    td.appendChild(a); tr.appendChild(td);
    tr.appendChild(el("td", "n", r.best_score + " / " + r.total)); tr.appendChild(el("td", "n", String(r.attempts)));
    tr.appendChild(el("td", "n", new Date(r.last_attempt).toLocaleDateString()));
    q.appendChild(tr);
  });
  box.appendChild(q);

  box.appendChild(el("h3", null, "Recent attempts"));
  const rc = el("table", "sat-table");
  rc.innerHTML = "<tr><th>Title</th><th>Score</th><th>Time</th><th>When</th></tr>";
  recent.data.forEach(r => {
    const tr = el("tr"), td = el("td"), a = el("a", null, pretty(r.quiz_id)); a.href = pageUrl(r.mode, r.quiz_id);
    td.appendChild(a); tr.appendChild(td);
    tr.appendChild(el("td", "n", r.score + " / " + r.total));
    tr.appendChild(el("td", "n", Math.floor(r.seconds / 60) + " min " + (r.seconds % 60) + " s"));
    tr.appendChild(el("td", "n", new Date(r.created_at).toLocaleString()));
    rc.appendChild(tr);
  });
  box.appendChild(rc);

  const reset = el("button", "sat-link", "Delete all my saved results"); reset.type = "button";
  reset.onclick = async () => {
    if (!reset.dataset.sure) { reset.dataset.sure = 1; reset.textContent = "This cannot be undone. Click again to delete everything."; return; }
    const { error } = await db.from("attempts").delete().eq("user_id", user.id);
    if (error) { console.error(error); toast("Could not delete."); return; }
    renderAccount();
  };
  box.appendChild(reset);
}

// ---------- start ----------
async function refresh() { paintNav(); await flushPending(); await Promise.all([markListing(), renderAccount()]); }

try {
  const { createClient } = await import("https://cdn.jsdelivr.net/npm/@supabase/supabase-js@2/+esm");
  db = createClient(SUPABASE_URL, SUPABASE_ANON_KEY, { auth: { flowType: "pkce" } });
  user = (await db.auth.getSession()).data.session?.user || null;
  await refresh();
  db.auth.onAuthStateChange((_event, session) => {
    const next = session?.user || null;
    if ((next?.id || null) === (user?.id || null)) return;
    user = next;
    setTimeout(refresh);                  // no Supabase calls inside this callback
  });
} catch (e) {
  console.error("sat-auth: could not start", e);
}
