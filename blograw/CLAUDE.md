# CLAUDE.md: blograw/ (Stat Mania SAT Prep blog)

A Quarto blog project modelled on `../../br/en` and `../../smroot/blograw`, built on the blogkit extension in
`_extensions/blogkit/` (copied from smroot; **do not edit it**, update it by copying from smroot or `quarto-blogkit`).

## Layout

- Sources: `posts/*.qmd` (flat), `index.qmd`, `about.qmd`, `authors.yml`, `site.css`, `starfield-include.html`, `img/`, `logo.svg`/`logo.png`.
- Output: `../blog/` (`output-dir: ../blog`). Edit sources, never the generated `blog/*.html`.
- Generated, don't hand-edit: `../blog/`, `_bk-hero-tools.html`, `authors/*.qmd`, `tags.qmd`, `categories.qmd`.
- Fresh checkout: run `QUARTO_PROJECT_DIR=$PWD python3 _extensions/blogkit/build_site_data.py` once (creates
  `_bk-hero-tools.html`), then `quarto render`. Single post: `quarto render posts/<post>.qmd`.
- Branding: site title "SAT Prep by Stat Mania", logo and gtag (`G-BEELJ2ZRED`) copied from `../../smroot/blograw`.
  Every post shows "by Stat Mania" as its subtitle (`posts/_metadata.yml`); a post may override `subtitle:`.

- Theme: light is the default. `theme-toggle.html` (site-wide include) hides Quarto's switch and adds a Font Awesome sun/moon button that calls Quarto's toggle; the landing page `../index.html` has its own button and shares the choice via `localStorage['quarto-color-scheme']` (`alternate` = dark).

## Posts

- Name files by topic slug, never with spaces or question marks.
- Front matter: `title`, `author` (must match a name/alias in `authors.yml`, default "Stat Mania"), `date` (real date, `date +%F`),
  `categories` (broad: SAT, Math, Reading and Writing, Strategy, Practice), `tags` (lowercase, hyphenated, reuse before inventing),
  `description`, `image` (a PNG from `../img/`, see Images).
- Use 2 to 4 categories per post, never the same set on every post.
- Math: write inline math as `$...$` and display math as `$$...$$`, never `\( \)`. Escape dollar amounts as `\$`.
  Inside JS strings (interactive posts) use `String.raw` so LaTeX backslashes survive.
- Use real Markdown lists and tables, not pasted bullets. Check every answer and worked solution by hand before publishing.
- Hand-written interactive blog quizzes use the shared template `_quiz.html` (do not copy its code into posts). Start from `_quiz-template.qmd`:
  the post only defines `window.QUIZ = [{q, o, a, h, e}, ...]` in a raw HTML block and then `{{< include ../_quiz.html >}}`.
  The template shows one question at a time with "Question n of N", answered/left/correct counts, a progress bar, numbered
  jump buttons, Previous/Next/Skip/Finish, a results screen with retake, and an Interactive/Text view toggle (`#quiz`, `#text`).
  It converts `$...$` to MathJax itself and loads MathJax if the page lacks it. Change quiz behaviour in `_quiz.html` only;
  a working example is `posts/interactive-sat-quiz.qmd`.

## Question bank, quizzes and mocks

Moved out of the blog. The bank, set recipes, build script and the generated `quiz/` and `mock/` pages live at the repo root; see `../CLAUDE.md`.
`_quiz.html` here is a symlink to `../_quiz.html` (the shared template). New quizzes come from the bank, not from hand-written posts.

## Images

- Every post needs relevant images: a PNG thumbnail (`image:`) and the SVG of the same base name in the body (with `fig-alt` and a caption). Never leave `../logo.png` as a post's thumbnail.
- Look in `img/` first. If nothing fits, draw an SVG (with `<title>`/`<desc>`) and make the PNG with `python3 svg2og.py img/<name>.svg`
  (needs cairosvg, pillow). Use the SVG in the body (with `fig-alt` and a caption) and the PNG as `image:`.

## Updating this file

Whenever the user writes "note it" (any case: Note it, NOTE IT, note it), add the rule they just stated to the proper section of this
file (or create a section).
