# Source for homework.ipynb and solution.ipynb. Build with: python tools/notebooks.py check modules/vector-spaces

# %% [markdown]
# # Vectors, matrices and linear transformations
#
# Homework for the [interactive module](https://vennahlot.github.io/learn/modules/vector-spaces/).
#
# You will build linear algebra's core operations from scratch, in plain Python lists, and check each
# one against numpy. No numpy in your solutions: the point is to see that every operation is a few lines
# of arithmetic with a clear geometric meaning.
#
# | Step | You build | The idea |
# |---|---|---|
# | 1 | `add`, `scale` | the two things you can do with vectors |
# | 2 | `combine` | linear combinations: everything else is built from these |
# | 3 | `dot`, `matvec` | a matrix times a vector, two ways |
# | 4 | `matmul` | multiplying matrices = doing one transformation after another |
# | 5 | `matrix_of` | any linear function *is* a matrix: just ask where the basis goes |
# | 6 | `project`, `projection_matrix` | the closest point on a line |
# | 7 | `rref` | Gaussian elimination, and rank |
# | 8 | `null_space` | the inputs a matrix sends to zero |
# | 9 | `inverse`, `change_basis` | the same transformation in a better basis |
#
# **How to work:** replace each `raise NotImplementedError` with your code, run the cell, then run the
# check cell below it. Later steps use earlier ones.
#
# **Conventions:** a vector is a list of numbers, `[2, 1]`. A matrix is a list of rows,
# `[[2, -1], [1, 1]]`, so `A[i][j]` is row `i`, column `j`.

# %%
import random
import numpy as np


def close(a, b, tol=1e-9):
    """True if two numbers, vectors or matrices are equal up to rounding."""
    return np.allclose(np.array(a, dtype=float), np.array(b, dtype=float), atol=tol)


def columns(A):
    """The columns of A, as a list of vectors."""
    return [[row[j] for row in A] for j in range(len(A[0]))]


def from_columns(cols):
    """The matrix whose columns are the given vectors."""
    return [[col[i] for col in cols] for i in range(len(cols[0]))]


def random_matrix(m, n):
    return [[random.randint(-5, 5) for _ in range(n)] for _ in range(m)]


random.seed(0)
print("columns([[2, -1], [1, 1]]) =", columns([[2, -1], [1, 1]]))

# %% [markdown]
# ## Step 1: adding and scaling
#
# Two operations define a vector space: add two vectors (entry by entry) and multiply a vector by a
# number (every entry). Geometrically: put arrows tip to tail; stretch an arrow.

# %%
def add(u, v):
    """u + v, entry by entry."""
    # >>> TODO: return a new list
    return [a + b for a, b in zip(u, v)]
    # <<<


def scale(c, v):
    """The number c times the vector v."""
    # >>> TODO: return a new list
    return [c * a for a in v]
    # <<<

# %%
# Check
assert add([1, 2], [3, 4]) == [4, 6]
assert scale(3, [1, -2, 0.5]) == [3, -6, 1.5]
assert add([1, 2, 3], scale(-1, [1, 2, 3])) == [0, 0, 0]
print("✓ Step 1")

# %% [markdown]
# ## Step 2: linear combinations
#
# A **linear combination** of vectors `v1, v2, ...` with weights `c1, c2, ...` is `c1·v1 + c2·v2 + ...`.
# For example, `[2, 1]` is `2·[1, 0] + 1·[0, 1]`: the coordinates of a vector are its weights on the
# basis vectors. Write `combine(weights, vectors)` using `add` and `scale`.

# %%
def combine(weights, vectors):
    """weights[0]*vectors[0] + weights[1]*vectors[1] + ..."""
    # >>> TODO: start from a zero vector and add each scaled vector
    total = [0] * len(vectors[0])
    for c, v in zip(weights, vectors):
        total = add(total, scale(c, v))
    return total
    # <<<

# %%
# Check
assert combine([2, 1], [[1, 0], [0, 1]]) == [2, 1]
assert combine([2, 1], [[2, 1], [-1, 1]]) == [3, 3]
assert combine([1, 1, 1], [[1, 0, 0], [0, 2, 0], [0, 0, 3]]) == [1, 2, 3]
print("✓ Step 2")

# %% [markdown]
# ## Step 3: a matrix times a vector, two ways
#
# `A v` has two readings, and you should be able to switch between them:
#
# - **Column picture:** `A v` is the linear combination of `A`'s **columns**, with `v`'s entries as weights.
#   This is the geometric one: column `j` is where basis vector `j` lands.
# - **Row picture:** entry `i` of `A v` is the **dot product** of row `i` with `v`
#   (multiply matching entries, then sum). This is how you compute by hand.
#
# Write `dot`, then `matvec` using the column picture (`columns` and `combine`).
# The check confirms the row picture gives the same answer.

# %%
def dot(u, v):
    """Sum of the products of matching entries."""
    # >>> TODO: one line
    return sum(a * b for a, b in zip(u, v))
    # <<<


def matvec(A, v):
    """A times v, as a combination of A's columns."""
    # >>> TODO: one line with combine and columns
    return combine(v, columns(A))
    # <<<

# %%
# Check
A = [[2, -1], [1, 1]]
assert dot([1, 2, 3], [4, 5, 6]) == 32
assert matvec(A, [2, 1]) == [3, 3]
for _ in range(20):
    M, v = random_matrix(3, 4), [random.randint(-5, 5) for _ in range(4)]
    row_picture = [dot(row, v) for row in M]
    assert matvec(M, v) == row_picture
    assert close(matvec(M, v), np.array(M) @ np.array(v))
print("✓ Step 3")

# %% [markdown]
# ## Step 4: multiplying matrices
#
# Applying `B` and then `A` to a vector is `A(B v)`. Is there one matrix that does both at once?
# Yes, `A B`, and the column picture tells you what it is: column `j` of `A B` is where basis vector `j`
# ends up, which is `A` applied to column `j` of `B`.
#
# Write `matmul(A, B)` that way: apply `matvec(A, ·)` to each column of `B`, then `from_columns`.
# The check also shows that **order matters**: shear then rotate is not rotate then shear.

# %%
def matmul(A, B):
    """The matrix product A B: first B, then A."""
    # >>> TODO: A applied to each column of B
    return from_columns([matvec(A, col) for col in columns(B)])
    # <<<

# %%
# Check
R = [[0, -1], [1, 0]]   # rotate 90° counterclockwise
S = [[1, 1], [0, 1]]    # shear right
assert matmul(R, S) == [[0, -1], [1, 1]]
assert matmul(S, R) == [[1, -1], [1, 0]]
assert matmul(R, S) != matmul(S, R)
for _ in range(20):
    A, B, v = random_matrix(2, 3), random_matrix(3, 4), [random.randint(-5, 5) for _ in range(4)]
    assert close(matmul(A, B), np.array(A) @ np.array(B))
    assert matvec(matmul(A, B), v) == matvec(A, matvec(B, v)), "(AB)v should equal A(Bv)"
print("✓ Step 4: RS =", matmul(R, S), " SR =", matmul(S, R))

# %% [markdown]
# ## Step 5: every linear function is a matrix
#
# A function `f` is **linear** if `f(u + v) = f(u) + f(v)` and `f(c·v) = c·f(v)`. Then
# `f(v) = f(v1·e1 + v2·e2 + ...) = v1·f(e1) + v2·f(e2) + ...`: knowing where the basis vectors go
# tells you everything. So the matrix of `f` is just `[f(e1) f(e2) ...]` as columns.
#
# Write `matrix_of(f, n)` for a function on vectors of length `n`.

# %%
def matrix_of(f, n):
    """The matrix whose columns are f(e1), ..., f(en)."""
    # >>> TODO: build each basis vector e_j, apply f, use the results as columns
    basis = [[1 if i == j else 0 for i in range(n)] for j in range(n)]
    return from_columns([f(e) for e in basis])
    # <<<

# %%
# Check
rotate = lambda v: [-v[1], v[0]]                    # 90° counterclockwise
stretch = lambda v: [2 * v[0], v[1], -v[2]]         # stretch x, flip z
assert matrix_of(rotate, 2) == R
assert matrix_of(stretch, 3) == [[2, 0, 0], [0, 1, 0], [0, 0, -1]]
assert matvec(matrix_of(rotate, 2), [3, 4]) == rotate([3, 4])

shift = lambda v: [v[0] + 1, v[1]]                  # moving every point is NOT linear
M = matrix_of(shift, 2)
print("shift([3, 4]) =", shift([3, 4]), " but matvec(matrix_of(shift), [3, 4]) =", matvec(M, [3, 4]))
assert matvec(M, [3, 4]) != shift([3, 4])
print("✓ Step 5: a linear map must send 0 to 0; shifting doesn't, so no matrix can do it.")

# %% [markdown]
# ## Step 6: projection onto a line
#
# The closest point to `v` on the line through `u` is `c·u` with `c = (u·v) / (u·u)`. What's left over,
# `v − c·u`, is perpendicular to `u` (its dot product with `u` is 0).
#
# Projection is linear, so it has a matrix: `P = u uᵀ / (uᵀu)`, i.e. `P[i][j] = u[i]·u[j] / (u·u)`.
# Projecting twice changes nothing, so `P P = P`.

# %%
def project(v, u):
    """The point on the line through u closest to v."""
    # >>> TODO: c = dot(u, v) / dot(u, u), then scale
    return scale(dot(u, v) / dot(u, u), u)
    # <<<


def projection_matrix(u):
    """The matrix that projects onto the line through u."""
    # >>> TODO: P[i][j] = u[i] * u[j] / dot(u, u)
    d = dot(u, u)
    return [[ui * uj / d for uj in u] for ui in u]
    # <<<

# %%
# Check
u, v = [2, 1], [1, 3]
p = project(v, u)
assert close(p, [2, 1])
assert close(dot(add(v, scale(-1, p)), u), 0), "the leftover should be perpendicular to u"
P = projection_matrix(u)
assert close(P, [[0.8, 0.4], [0.4, 0.2]])
assert close(matmul(P, P), P), "projecting twice = projecting once"
u3, v3 = [1, 1, 1], [3, 0, 6]
assert close(matvec(projection_matrix(u3), v3), project(v3, u3))
assert close(project(v3, u3), [3, 3, 3])
print("✓ Step 6")

# %% [markdown]
# ## Step 7: Gaussian elimination and rank
#
# The **column space** of `A` is every possible output `A v`: all combinations of the columns. Its
# dimension is the **rank**. A 2×2 matrix whose columns point the same way squashes the plane onto a
# line: rank 1.
#
# To find the rank, reduce `A` to **reduced row echelon form** (RREF). Row operations (swap rows, scale a
# row, add a multiple of one row to another) don't change which column combinations are zero, so they
# reveal the structure. For each column `c`, left to right:
#
# 1. Among the rows not used yet, pick the one with the largest `abs(R[i][c])`. If it's ~0 (below `tol`),
#    this column has no pivot: skip it.
# 2. Swap that row up to position `r` (the next unused row) and divide it by its pivot value, so the pivot is 1.
# 3. Subtract multiples of row `r` from **every other** row to make the rest of column `c` zero.
# 4. Record `c` as a pivot column; move on to row `r + 1`.
#
# Return `(R, pivots)`. The rank is the number of pivots.

# %%
def rref(A, tol=1e-10):
    """Reduced row echelon form of A, and the list of pivot columns."""
    R = [[float(x) for x in row] for row in A]   # work on a copy
    m, n = len(R), len(R[0])
    pivots, r = [], 0
    # >>> TODO: the four steps above, for c in range(n), stopping when r == m
    for c in range(n):
        if r == m:
            break
        best = max(range(r, m), key=lambda i: abs(R[i][c]))
        if abs(R[best][c]) < tol:
            continue
        R[r], R[best] = R[best], R[r]
        R[r] = [x / R[r][c] for x in R[r]]
        for i in range(m):
            if i != r:
                R[i] = add(R[i], scale(-R[i][c], R[r]))
        pivots.append(c)
        r += 1
    # <<<
    return R, pivots


def rank(A):
    return len(rref(A)[1])

# %%
# Check
R_, piv = rref([[1, 2, 3], [2, 4, 7]])
assert piv == [0, 2] and close(R_, [[1, 2, 0], [0, 0, 1]]), (R_, piv)
assert rank([[2, 1], [1, 0.5]]) == 1, "parallel columns: rank 1"
assert rank([[2, -1], [1, 1]]) == 2
assert rank([[1, 0, 0], [0, 1, 0], [0, 0, 1]]) == 3
for _ in range(50):
    A = random_matrix(random.randint(1, 5), random.randint(1, 5))
    assert rank(A) == np.linalg.matrix_rank(np.array(A)), A
B = random_matrix(5, 2)
assert rank(matmul(B, random_matrix(2, 5))) <= 2, "a product through 2 dimensions has rank at most 2"
print("✓ Step 7")

# %% [markdown]
# ## Step 8: the null space
#
# The **null space** of `A` is every `x` with `A x = 0`: the directions the matrix flattens. It is a
# subspace too (sums and multiples of solutions are solutions).
#
# RREF gives a basis directly. Each non-pivot ("free") column `f` gives one basis vector `x`:
# set `x[f] = 1`, every other free entry to 0, and for each pivot row `i` with pivot column `p`,
# set `x[p] = -R[i][f]`.
#
# **Rank–nullity:** rank + (number of null space vectors) = number of columns. Every input dimension
# either survives into the output or gets flattened.

# %%
def null_space(A):
    """A list of vectors forming a basis of {x : A x = 0}."""
    R, pivots = rref(A)
    n = len(A[0])
    # >>> TODO: one basis vector per free column
    basis = []
    for f in range(n):
        if f in pivots:
            continue
        x = [0.0] * n
        x[f] = 1.0
        for i, p in enumerate(pivots):
            x[p] = -R[i][f]
        basis.append(x)
    return basis
    # <<<

# %%
# Check
N = null_space([[2, 1], [1, 0.5]])
assert len(N) == 1 and close(N[0], [-0.5, 1]), N
assert null_space([[2, -1], [1, 1]]) == [], "full rank: only 0 goes to 0"
for _ in range(50):
    A = random_matrix(random.randint(1, 4), random.randint(1, 5))
    N = null_space(A)
    assert rank(A) + len(N) == len(A[0]), "rank-nullity"
    for x in N:
        assert close(matvec(A, x), [0] * len(A))
print("✓ Step 8")

# %% [markdown]
# ## Step 9: change of basis
#
# Coordinates depend on the basis. If the columns of `B` are a new basis, the vector with new coordinates
# `c` is `B c` in standard coordinates. Going back: `c = B⁻¹ v`.
#
# **Inverse via RREF:** reduce `[A | I]` (A with the identity glued on the right). If the left half
# becomes `I`, the right half is `A⁻¹`. If `A` has fewer than `n` pivots, it squashes space and has no
# inverse: raise `ValueError`.
#
# The same transformation `A` in the new basis is `B⁻¹ A B`: convert to standard coordinates, apply `A`,
# convert back. Pick the right basis and a matrix becomes simple. That's the idea behind
# eigendecomposition and SVD (Module 3).

# %%
def inverse(A):
    """A⁻¹ by Gauss-Jordan elimination. ValueError if A is singular."""
    # >>> TODO: rref of [A | I]; check the pivots; return the right half
    n = len(A)
    R, pivots = rref([row + [1 if i == j else 0 for j in range(n)] for i, row in enumerate(A)])
    if pivots[:n] != list(range(n)):
        raise ValueError("matrix is singular")
    return [row[n:] for row in R]
    # <<<


def change_basis(A, B):
    """The matrix of the transformation A, written in the basis given by B's columns."""
    # >>> TODO: B⁻¹ A B
    return matmul(matmul(inverse(B), A), B)
    # <<<

# %%
# Check
B = [[1, -1], [1, 1]]                     # basis b1 = (1, 1), b2 = (-1, 1)
assert close(matvec(inverse(B), [2, 1]), [1.5, -0.5]), "(2, 1) = 1.5·b1 − 0.5·b2"
try:
    inverse([[2, 1], [1, 0.5]])
    raise AssertionError("a singular matrix should raise ValueError")
except ValueError:
    pass
for _ in range(20):
    A = random_matrix(3, 3)
    if rank(A) == 3:
        assert close(matmul(A, inverse(A)), [[1, 0, 0], [0, 1, 0], [0, 0, 1]])

A = [[2, 1], [1, 2]]
D = change_basis(A, [[1, 1], [1, -1]])
print("A in the basis (1, 1), (1, -1):", [[round(x, 9) + 0 for x in row] for row in D])
assert close(D, [[3, 0], [0, 1]])
print("✓ Step 9: in that basis, A just stretches one axis by 3 and leaves the other alone.")

# %% [markdown]
# ## Wrap-up
#
# Everything in this notebook is a few lines of arithmetic, and each has a picture:
#
# - `A v` is a combination of `A`'s columns: where the basis vectors land.
# - `A B` is "first `B`, then `A`". Order matters.
# - The rank is how many dimensions survive; the null space is what gets flattened.
# - Projection finds the closest point on a line; the leftover is perpendicular.
# - A change of basis can turn a mixed-up matrix into a plain stretch.
#
# **Why it matters for LLMs:** a transformer is mostly matrix multiplications (`y = W x`, with `x` a token's
# vector). Two linear layers in a row collapse into one matrix (`W2 W1`), which is why networks need
# nonlinear activations between them. LoRA fine-tunes a model by adding a **low-rank** matrix, and
# attention scores are dot products.
#
# **Going further (no checks):**
#
# - Use `rref` to write `solve(A, b)` for any system `A x = b`, reporting "no solution" or "infinitely many".
# - Time your `matmul` against `np.array(A) @ np.array(B)` for 200×200 matrices. Why is numpy hundreds of
#   times faster? (Course 6 is about exactly this.)
