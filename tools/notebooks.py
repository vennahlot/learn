"""Build and check a module's notebooks from one source file.

Source: modules/<slug>/notebook.py, in "percent" format:

    # %% [markdown]
    # # A heading
    # Some text.

    # %%
    def add(a, b):
        # >>> TODO: return the sum of a and b
        return a + b
        # <<<

Lines between "# >>> TODO: <hint>" and "# <<<" are the solution. In homework.ipynb they are
replaced by "# TODO: <hint>" and "raise NotImplementedError", at the same indentation.
In solution.ipynb the two marker lines are dropped.

    python tools/notebooks.py build modules/<slug>    write homework.ipynb and solution.ipynb
    python tools/notebooks.py check modules/<slug>    build, then run both:
        the solution must run without errors; in the homework every error must be NotImplementedError.

Needs: pip install nbformat nbclient ipykernel
"""
import re
import sys
from pathlib import Path

import nbformat
from nbformat.v4 import new_code_cell, new_markdown_cell, new_notebook

TODO = re.compile(r"^(\s*)# >>> TODO:\s*(.*)$")
END = re.compile(r"^\s*# <<<\s*$")


def cells(src):
    """Split percent-format source into (kind, text) pairs."""
    out, kind, buf = [], None, []
    for line in src.splitlines():
        if line.startswith("# %%"):
            if kind:
                out.append((kind, buf))
            kind, buf = ("markdown" if "[markdown]" in line else "code"), []
        elif kind:
            buf.append(line)
    if kind:
        out.append((kind, buf))
    result = []
    for kind, lines in out:
        while lines and not lines[-1].strip():
            lines.pop()
        while lines and not lines[0].strip():
            lines.pop(0)
        if kind == "markdown":
            lines = [l[2:] if l.startswith("# ") else l.lstrip("#") for l in lines]
        result.append((kind, "\n".join(lines)))
    return result


def render(code, solution):
    out, skipping = [], False
    for line in code.splitlines():
        m = TODO.match(line)
        if m:
            if not solution:
                out += [f"{m[1]}# TODO: {m[2]}", f"{m[1]}raise NotImplementedError"]
                skipping = True
            continue
        if END.match(line):
            skipping = False
            continue
        if not skipping:
            out.append(line)
    return "\n".join(out)


def build(folder):
    folder = Path(folder)
    parts = cells((folder / "notebook.py").read_text())
    for name, solution in (("homework.ipynb", False), ("solution.ipynb", True)):
        nb = new_notebook(metadata={
            "kernelspec": {"name": "python3", "display_name": "Python 3", "language": "python"},
            "language_info": {"name": "python"},
        })
        for kind, text in parts:
            if kind == "markdown":
                nb.cells.append(new_markdown_cell(text))
            else:
                nb.cells.append(new_code_cell(render(text, solution)))
        # Stable cell ids keep diffs small between builds.
        for i, c in enumerate(nb.cells):
            c.id = f"c{i:03d}"
        nbformat.write(nb, folder / name)
        print("wrote", folder / name)


def check(folder):
    from nbclient import NotebookClient

    build(folder)
    folder = Path(folder)
    ok = True
    for name, allowed in (("solution.ipynb", set()), ("homework.ipynb", {"NotImplementedError"})):
        nb = nbformat.read(folder / name, as_version=4)
        NotebookClient(nb, timeout=120, allow_errors=True, resources={"metadata": {"path": str(folder)}}).execute()
        errors = [(i, o.ename, o.evalue) for i, c in enumerate(nb.cells) if c.cell_type == "code"
                  for o in c.get("outputs", []) if o.output_type == "error"]
        bad = [e for e in errors if e[1] not in allowed]
        print(f"{name}: {len(errors)} errors, {len(bad)} unexpected")
        for i, ename, evalue in bad:
            ok = False
            print(f"  cell {i}: {ename}: {evalue}")
    sys.exit(0 if ok else 1)


if __name__ == "__main__":
    if len(sys.argv) != 3 or sys.argv[1] not in ("build", "check"):
        sys.exit(__doc__)
    {"build": build, "check": check}[sys.argv[1]](sys.argv[2])
