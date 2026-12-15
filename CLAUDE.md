# SAT Prep (Stat Mania)

## Scope
- We focus on the SAT **Math** section only.
- Deliverables: learning materials, quizzes, and real-looking mock tests.

## Conventions
- When the user says "note it", save the instruction in this CLAUDE.md (not in the memory directory).

## Decisions (2026-12-15)
- Question bank in YAML (`bank/`); quizzes and mocks are generated from it by `tools/build_sets.py`. Details in the "Question bank" section below.
- Mocks follow the Digital SAT format: 2 modules x 22 questions, 35 min each, module 2 harder (adaptive-style fixed mix).
- All questions are original; never copy College Board material.
- Planned later: Supabase DB with Google login to track users' test progress. Keep question ids stable and permanent (`alg-0001`, ...) because progress rows will key on them.

## Layout and question bank
- `bank/taxonomy.yml` (4 domains, 19 skills), `bank/questions/<domain>.yml` (the questions), `bank/sets/<set-id>.yml` (recipes: which questions go into a quiz or mock).
- `tools/build_sets.py` reads the bank and writes generated pages: `quiz/<id>.qmd` (kind `quiz`), `mock/<id>.qmd` (kind `mock`), `_review/<id>.qmd` (recipes with `drafts: true`, gitignored). Never hand-edit generated pages.
- `quiz/index.qmd` and `mock/index.qmd` are hand-written listing pages (Quarto listing of the pages in that folder, newest first). New sets show up there automatically after `quarto render`.
- Root Quarto project (`_quarto.yml`) renders `index.qmd`, `quiz/*.qmd`, `mock/*.qmd` into the same folders. `blograw/` is the blog only (renders to `blog/`).
- `_quiz.html` (root) is the shared interactive quiz template; `blograw/_quiz.html` is a symlink to it. Change quiz behaviour there only.
- Workflow: `python3 tools/build_sets.py` (`--check` only validates), then `quarto render` from the repo root. Draft review: `quarto render _review/review-<domain>.qmd`.
- Question schema: `id` (`alg|adv|psd|geo-NNNN`, permanent), `domain`, `skill`, `difficulty` 1-3, `type` (`mcq` | `grid-in`), `q`, `o` + `a` (index; mcq) or `a` (string; grid-in), `h`, `e`, `status` (`draft` | `verified`). Strings in single quotes (double a literal `'`), math as `$...$`, dollars as `\$`. Tables: HTML `<table class="qz-table">`.
- New questions are written as `draft` by Claude; the user reviews and sets `verified`. Only `verified` questions go into sets. Claude re-derives numeric answers with a script first.
- Recipes: `ids: [...]`, or `filter` + `count` (or `count: all`), or `mix: {domain: n}`, or `modules: [...]` (mocks). `order: difficulty|id`, else a seeded shuffle (`seed`, default the set id). Mocks never reuse questions from earlier mocks. `enabled: false` skips a set and prints how many questions it still needs.
- `_quiz.html` supports: `mcq` and `grid-in` questions (grid-in answers are matched numerically, so `7`, `14/2` and `7.0` all match `a: '7'`; list several accepted forms in `a: ['0.5', '1/2']` if needed), a per-domain score breakdown on the results screen, and a mock mode. Mock mode is switched on by `window.QUIZ_CONFIG` (generated for recipes with `kind: mock`): timed modules (`time_limit_min`), mark for review, a review screen before each module is submitted, a break screen between modules, no feedback until the end, then the score by module and domain plus a question-by-question review. Auto-submits when time runs out. The result is a raw score, not the scaled 200-800 score.
- Progress hook for the later Supabase work: if `window.QUIZ_ON_FINISH(result)` exists it is called once at the end of a quiz or mock with `{quizId, mode, startedAt, seconds, items: [{id, module, answer, correct, flagged}]}`. Generated pages set `window.QUIZ_ID` to the set id.
- `bank/sets/review-mock-preview.yml` builds `_review/review-mock-preview.html`, a preview of the mock interface (not published). Still missing: built-in calculator, per-module difficulty control for mocks (module 2 harder), a cap on how many grid-in questions a mock draws.

## Accounts and progress (Supabase)
- Project `nxcpwpomuwzgdvlmpzlk` (free tier). Google sign-in only (Email provider off). URL/key in `sat-config.js` (publishable key only; never the secret key).
- `supabase/001_progress.sql` (tables `attempts`, `attempt_items`, RPC `save_attempt`, view `my_quiz_progress`; RLS: users see only their own rows, writes only through `save_attempt`) and `supabase/002_keepalive.sql` (public `keepalive` table for the cron ping that stops the 7-day pause). Run once in the SQL Editor; later changes go in new numbered files.
- `sat-auth.js` (loaded on every page via `auth-include.html`): navbar Sign in / My progress / Sign out, defines `window.QUIZ_ON_FINISH` to save results, queues a result in localStorage if the student is signed out and saves it after sign-in, marks attempted quizzes on the quiz list, and renders `account.html` ("My progress").
- Practice scores come from the browser and are trusted. Mock grading must move to the server before mocks are used for anything that matters.
