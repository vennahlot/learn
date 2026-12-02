# learn

Interactive modules: step through an example in the browser, then build it yourself in a notebook.

**Open it:** https://vennahlot.github.io/learn/

## Specializations

- **LLMs and AI Agents**: [outline](https://vennahlot.github.io/learn/specialization/?id=llm-agents)
  - [Vectors, matrices and linear transformations](https://vennahlot.github.io/learn/modules/vector-spaces/) (Course 1, Module 1): lessons 1–5 of 7, lab
  - [Agent loops: from workflows to autonomous agents](https://vennahlot.github.io/learn/modules/agent-loops/) (Course 11, Module 1)

## Standalone modules (English / 中文)

- [Household money → the three financial statements](https://vennahlot.github.io/learn/household-finance/)
- [How search works: the inverted index](https://vennahlot.github.io/learn/inverted-index/)
- [How a Qimen Dunjia chart is cast](https://vennahlot.github.io/learn/qimen-dunjia/)
- [How a Liuyao hexagram is cast](https://vennahlot.github.io/learn/liuyao/)

## How it is built

- `catalog.js` lists every specialization, course and module. The home page and
  `specialization/?id=…` render from it.
- A module is a folder of items: a hub (`index.html`), lessons and a final quiz (one HTML file each, played by
  `assets/lesson.js`), and a lab (`homework.ipynb` and `solution.ipynb`, built from `notebook.py`).
- Plain HTML, CSS and JavaScript (`assets/`), no build step. GitHub Pages serves `main` as is
  (`.nojekyll`), so a push to `main` is a deploy.

## Add a module

1. Create `modules/<slug>/index.html` and `modules/<slug>/notebook.py`.
2. `pip install nbformat nbclient ipykernel`, then `python tools/notebooks.py check modules/<slug>`
   to build both notebooks and run them.
3. In `catalog.js`, set the module's `status: 'ready'` and add a `summary`.
