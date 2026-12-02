# learn: working rules

Static site on GitHub Pages (`main` is deployed as is). No build step for pages, no dependencies.

## Structure
- `catalog.js` is the single source of truth: specializations → tracks → courses → modules → items.
  Pages render from it; never hardcode lists elsewhere.
- Modules are the reusable unit. Slugs are descriptive (`vector-spaces`), never course numbers,
  because one course or module can appear in several specializations.
- A module is a collection of **items**, listed in its catalog entry: several lessons, one lab, one final quiz.
  `modules/<slug>/index.html` is the hub (rendered by `site.js` from `[data-hub]`).
  Each lesson or quiz is `modules/<slug>/<item id>.html`. Unbuilt items have `status: 'planned'`.
- Older lessons (`household-finance/`, `inverted-index/`, `qimen-dunjia/`, `liuyao/`) are standalone
  modules: keep their folders and URLs, leave them bilingual, don't restyle them.
  `modules/agent-loops/` is still a one-page module from before items existed; convert it when we reach Course 11.

## Lessons and quizzes (Brilliant-style)
- Built on `assets/lesson.js` (player) + `assets/plane.js` (coordinate plane) + `assets/lesson.css`.
  A lesson file is mostly data: `Lesson.run({pages, recap})`; a final quiz is `Lesson.run({pages, quiz: true})`.
  Block types are documented at the top of `lesson.js`; add new widget types there, not in lesson files.
- Scaffold slowly: one idea per page, short text, then something to do (drag, slide, tap, predict).
  Continue stays locked until the page's task or question is done.
- Questions are part of learning, not tests: answer by manipulating a visual where possible
  (tap the point, pick the picture, predict then reveal). Every wrong option gets its own explanation
  (`why` / `mistakes`), targeting the likely misconception. One question per page.
- Final quiz: several pages of the same interactive question types, mixing every lesson in the module.

## Content
- English only for new content.
- Build one item at a time; the owner reviews and adjusts. Don't scaffold ahead.
- Minimalist, practical design: `assets/site.css` and `assets/lesson.css`; no decorative color bars,
  badges or shadows. Color only where it carries meaning (u blue, v orange, result ink, target star).

## Lab notebooks
- One lab per module: `modules/<slug>/notebook.py` (percent format) builds `homework.ipynb` and `solution.ipynb`.
  Never edit the `.ipynb` files by hand. `# >>> TODO: hint` … `# <<<` marks a solution block.
- Each step: a markdown explanation, a TODO cell, a check cell with `assert`s that prints `✓ Step n`.
- Plain Python (plus numpy when needed). No real LLM or API keys: mock any model in the notebook.
  Notebooks must run in Colab as a single file, so no imports from sibling files.
- Before committing: `python tools/notebooks.py check modules/<slug>` (needs
  `pip install nbformat nbclient ipykernel`). The solution must pass; the homework may only raise
  `NotImplementedError`.
