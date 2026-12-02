# Source for homework.ipynb and solution.ipynb. Build with: python tools/notebooks.py check modules/agent-loops

# %% [markdown]
# # Agent loops: from workflows to autonomous agents
#
# Homework for the [interactive module](https://vennahlot.github.io/learn/modules/agent-loops/).
#
# You will build, in plain Python, the main ways to put a language model inside a program, going from
# **code decides every step** to **the model decides every step**:
#
# | Step | You build | Who decides what happens next |
# |---|---|---|
# | 1 | One model call | — |
# | 2 | Prompt chaining | code |
# | 3 | Routing | code (the model only picks a label) |
# | 4 | Parallelization | code |
# | 5–7 | The ReAct agent loop | the model |
# | 8 | Plan-and-execute | the model plans, code executes |
# | 9 | Reflexion | the model, checked by code |
#
# **The model is a mock.** `llm(messages)` works like a chat-model API: a list of messages in, text out.
# Behind it is a short hand-written policy, so it is free, needs no API key and always replies the same way.
# That is on purpose: in this module the interesting part is the code *around* the model, and that code
# would be the same with a real one.
#
# **How to work:** each step has a cell with a `TODO`. Replace `raise NotImplementedError` with your code,
# run the cell, then run the check cell below it. Later steps use earlier ones.

# %% [markdown]
# ## Setup: tools and the mock model
#
# Run these two cells. You only need to know what they *provide*:
#
# - `lookup(name)` returns the year a landmark was completed, e.g. `lookup("Eiffel Tower") == "1889"`.
#   It takes 0.3 s, like a network call, and raises `LookupError` for unknown names.
# - `calc(expression)` evaluates arithmetic such as `"1889 - 1886"` or `"abs(3 - 7)"`.
# - `TOOLS` maps tool names to those functions.
# - `llm(messages)` is the model. `llm.calls` counts calls; `llm.reset()` sets it to 0.
# - Prompts the mock understands: `EXTRACT`, `CLASSIFY`, `ANSWER`, `REACT`, `PLAN`, `REFLECT`.

# %%
import ast, operator, re, time
from concurrent.futures import ThreadPoolExecutor

YEARS = {"Eiffel Tower": 1889, "Statue of Liberty": 1886, "Big Ben": 1859,
         "Golden Gate Bridge": 1937, "Sydney Opera House": 1973}
LATENCY = 0.3  # seconds per lookup


def lookup(name):
    """The year a landmark was completed, as text. Raises LookupError for unknown names."""
    time.sleep(LATENCY)
    for key, year in YEARS.items():
        if key.lower() == name.strip().lower():
            return str(year)
    raise LookupError(f"no entry for {name.strip()!r}")


_OPS = {ast.Add: operator.add, ast.Sub: operator.sub, ast.Mult: operator.mul,
        ast.Div: operator.truediv, ast.USub: operator.neg}


def calc(expression):
    """Evaluate + - * / ( ) and abs() on numbers. Unlike eval(), it can't run arbitrary code."""
    def ev(n):
        if isinstance(n, ast.Constant) and isinstance(n.value, (int, float)):
            return n.value
        if isinstance(n, ast.BinOp) and type(n.op) in _OPS:
            return _OPS[type(n.op)](ev(n.left), ev(n.right))
        if isinstance(n, ast.UnaryOp) and type(n.op) in _OPS:
            return _OPS[type(n.op)](ev(n.operand))
        if isinstance(n, ast.Call) and getattr(n.func, "id", "") == "abs" and len(n.args) == 1:
            return abs(ev(n.args[0]))
        raise ValueError(f"can't calculate {expression.strip()!r}")
    try:
        result = ev(ast.parse(expression.strip(), mode="eval").body)
    except SyntaxError:
        raise ValueError(f"can't calculate {expression.strip()!r}")
    return str(int(result) if float(result).is_integer() else result)


TOOLS = {"lookup": lookup, "calc": calc}

# %%
# The mock model. Reading it is optional; it's here so nothing is hidden.

EXTRACT = "Extract the landmark names from the question. Reply with the names separated by commas, or NONE."
CLASSIFY = "Classify the request as one of: lookup, math, chat. Reply with the label only."
ANSWER = "Answer the question using only the facts given."
REACT = """You answer questions by using tools.
Tools:
  lookup[name]        the year a landmark was completed
  calc[expression]    the result of an arithmetic expression
Each turn, reply with a Thought line, then either an Action line or a Final Answer line:
Thought: <your reasoning>
Action: <tool>[<input>]
or
Thought: <your reasoning>
Final Answer: <the answer>"""
PLAN = """Write a plan to answer the question, one step per line, in the form
E<n> = <tool>[<input>]
A step can use the results of earlier steps by name (E1, E2, ...). Tools: lookup[name], calc[expression]."""
REFLECT = "Your previous attempt failed. In one sentence, say what to do differently next time."


def _landmarks(text):
    low = text.lower()
    return [k for _, k in sorted((low.find(k.lower()), k) for k in YEARS if k.lower() in low)]


def _unknown_names(question):
    return [m.group() for m in re.finditer(r"\b[A-Z][a-z]+(?: [A-Z][a-z]+)*", question) if m.start() > 0]


def _the(name):
    return name if name == "Big Ben" else "the " + name


def _cap(s):
    return s[0].upper() + s[1:]


def _older(years):
    (a, ya), (b, yb) = sorted(years.items(), key=lambda kv: kv[1])[:2]
    return f"{_cap(_the(a))} ({ya}) is older than {_the(b)} ({yb}), by {yb - ya} years."


def _one(name, year):
    return f"{_cap(_the(name))} was completed in {year}."


def _oldest(years):
    name = min(years, key=years.get)
    return f"{_cap(_the(name))} ({years[name]}) is the oldest."


def _compose(text):
    years = {}
    for line in text.splitlines():
        y, names = re.search(r"\b(1\d{3}|20\d{2})\b", line), _landmarks(line)
        if y and names and not line.lstrip().startswith("Question"):
            years.setdefault(names[0], int(y[1]))
    q = re.search(r"Question:\s*(.*)", text)
    if not years:
        return "I don't know."
    if len(years) == 1:
        return _one(*next(iter(years.items())))
    if len(years) > 2 or (q and "oldest" in q[1].lower()):
        return _oldest(years)
    return _older(years)


def _react(system, messages, question):
    done = {}  # (tool, input) -> observation text
    for i, m in enumerate(messages):
        a = re.search(r"Action:\s*(\w+)\s*\[(.*)\]", m["content"]) if m["role"] == "assistant" else None
        nxt = messages[i + 1] if i + 1 < len(messages) else None
        if a and nxt and nxt["content"].startswith("Observation:"):
            done[(a[1], a[2].strip())] = nxt["content"][len("Observation:"):].strip()
    names = _landmarks(question) or _unknown_names(question)
    if not names:
        return "Thought: I can't tell what this question is about.\nFinal Answer: I don't know."
    years = {}
    for name in names:
        obs = done.get(("lookup", name))
        if obs is None or obs.startswith("Error"):
            thought = "That lookup failed. Let me try again." if obs else f"I need the year {_the(name)} was completed."
            return f"Thought: {thought}\nAction: lookup[{name}]"
        years[name] = int(obs)
    if len(names) == 1:
        return f"Thought: I have what I need.\nFinal Answer: {_one(names[0], years[names[0]])}"
    if len(names) > 2:
        return f"Thought: The smallest year is the oldest.\nFinal Answer: {_oldest(years)}"
    apart = "apart" in question.lower()
    if apart and "Reflections:" not in system:
        expr = f"{years[names[0]]} - {years[names[1]]}"  # the mock's deliberate slip: question order
    else:
        expr = f"{max(years.values())} - {min(years.values())}"
    gap = done.get(("calc", expr))
    if gap is None:
        return f"Thought: Now the difference between the two years.\nAction: calc[{expr}]"
    if apart:
        return f"Thought: I have the gap.\nFinal Answer: They were built {gap} years apart."
    return f"Thought: The smaller year is the older one.\nFinal Answer: {_older(years)}"


def _plan(question):
    names = _landmarks(question)
    lines = [f"E{i} = lookup[{n}]" for i, n in enumerate(names, 1)]
    if len(names) == 2:
        lines.append("E3 = calc[abs(E1 - E2)]")
    return "\n".join(lines)


def _validate(messages):
    if not isinstance(messages, list) or not messages:
        raise TypeError(f"messages must be a non-empty list of dicts, got {type(messages).__name__}")
    for i, m in enumerate(messages):
        if not isinstance(m, dict) or set(m) != {"role", "content"}:
            raise TypeError(f'messages[{i}] must be a dict with exactly "role" and "content", got {m!r}')
        if m["role"] not in ("system", "user", "assistant", "tool"):
            raise ValueError(f'messages[{i}]["role"] must be system, user, assistant or tool, got {m["role"]!r}')
        if not isinstance(m["content"], str):
            raise TypeError(f'messages[{i}]["content"] must be a string')
        if m["role"] == "system" and i > 0:
            raise ValueError("a system message may only come first")
    if not any(m["role"] == "user" for m in messages):
        raise ValueError("messages need at least one user message")


class MockLLM:
    """A stand-in for a chat model: llm(messages) -> reply text."""

    def __init__(self):
        self.calls = 0

    def reset(self):
        self.calls = 0

    def __call__(self, messages):
        _validate(messages)
        self.calls += 1
        system = messages[0]["content"] if messages[0]["role"] == "system" else ""
        task = next(m["content"] for m in messages if m["role"] == "user")
        if system == EXTRACT:
            return ", ".join(_landmarks(task)) or "NONE"
        if system == CLASSIFY:
            if _landmarks(task) or re.search(r"\b(built|old|older|oldest|year)\b", task, re.I):
                return "lookup"
            return "math" if re.search(r"\d\s*[-+*/]\s*\d", task) else "chat"
        if system == ANSWER:
            return _compose(task)
        if system.startswith(REACT):
            return _react(system, messages, task)
        if system == PLAN:
            return _plan(task)
        if system == REFLECT:
            return "Subtract the earlier year from the later year, so a gap in years is never negative."
        return "Hello! I'm the mock model. I only understand the prompts defined in this notebook."


llm = MockLLM()


def show(messages):
    """Print a conversation, one message per block."""
    for m in messages:
        text = m["content"].splitlines()[0] + " …" if m["role"] == "system" else m["content"]
        print(f"{m['role']:>9} | " + text.replace("\n", "\n          | "))

print("Ready. lookup('Big Ben') =", lookup("Big Ben"))

# %% [markdown]
# ## Step 1: one model call
#
# A chat model takes a list of **messages**. Each message is a dict with a `role` and a `content` string:
#
# ```python
# [{"role": "system", "content": "You are ..."},   # instructions, always first
#  {"role": "user", "content": "the request"}]
# ```
#
# Later the list will also hold the model's own replies (`"assistant"`) and tool results (`"tool"`).
# Write `chat(system, user)`: build the two messages, call `llm`, return the reply.

# %%
def chat(system, user):
    """One system prompt, one user message, one model call. Returns the reply text."""
    # >>> TODO: build the messages list and return llm(messages)
    messages = [{"role": "system", "content": system}, {"role": "user", "content": user}]
    return llm(messages)
    # <<<

# %%
# Check
llm.reset()
reply = chat("You are a helpful assistant.", "Say hello.")
assert isinstance(reply, str) and reply.startswith("Hello"), reply
assert llm.calls == 1, f"expected 1 model call, got {llm.calls}"
print("✓ Step 1:", reply)

# %% [markdown]
# ## Step 2: prompt chaining
#
# Split a task into fixed steps, each a narrow model call or plain code. Our task:
# *"Which is older, the Eiffel Tower or the Statue of Liberty?"*
#
# 1. **Extract**: `chat(EXTRACT, question)` returns names like `"Eiffel Tower, Statue of Liberty"`, or `"NONE"`.
# 2. **Gate**: if the reply is `NONE`, stop and return `"I couldn't find a landmark in the question."`
#    A gate is code between calls that stops bad output from flowing on.
# 3. **Look up** each name with `lookup` (code calls the tool, not the model).
# 4. **Answer**: `chat(ANSWER, text)` where `text` holds the question and one fact per line:
#
# ```
# Question: Which is older, the Eiffel Tower or the Statue of Liberty?
# Facts:
# - Eiffel Tower: 1889
# - Statue of Liberty: 1886
# ```

# %%
def chain(question):
    """Prompt chaining: extract -> gate -> look up -> answer."""
    # >>> TODO: the four steps above
    reply = chat(EXTRACT, question)
    if reply.strip().upper() == "NONE":
        return "I couldn't find a landmark in the question."
    names = [n.strip() for n in reply.split(",") if n.strip()]
    facts = "\n".join(f"- {name}: {lookup(name)}" for name in names)
    return chat(ANSWER, f"Question: {question}\nFacts:\n{facts}")
    # <<<

# %%
# Check
llm.reset()
answer = chain("Which is older, the Eiffel Tower or the Statue of Liberty?")
assert "3 years" in answer, answer
assert llm.calls == 2, f"a chain makes exactly 2 model calls here, got {llm.calls}"
llm.reset()
stopped = chain("Which is older, my house or yours?")
assert "couldn't find" in stopped, stopped
assert llm.calls == 1, "the gate should stop the chain after the first call"
print("✓ Step 2:", answer)

# %% [markdown]
# ## Step 3: routing
#
# Different kinds of input deserve different handling. One cheap model call **classifies** the request;
# code **dispatches** to a handler. The handlers are given:
#
# - `"lookup"`: your `chain` from step 2
# - `"math"`: `do_math`, which never calls the model (the calculator is cheaper and exact)
# - `"chat"`: a friendly reply
#
# Write `route(question)`. Clean up the label (`.strip().lower()`), and if it isn't a known handler,
# fall back to `"chat"`: never trust a model to stay inside your label set.

# %%
def do_math(question):
    expression = re.search(r"[\d\s.+\-*/()]+[\d)]", question).group()
    return calc(expression)


HANDLERS = {
    "lookup": lambda q: chain(q),
    "math": do_math,
    "chat": lambda q: chat("You are a friendly assistant.", q),
}


def route(question):
    """Routing: classify with one model call, then dispatch in code."""
    # >>> TODO: label = chat(CLASSIFY, question), cleaned; pick the handler (fallback "chat"); call it
    label = chat(CLASSIFY, question).strip().lower()
    handler = HANDLERS.get(label, HANDLERS["chat"])
    return handler(question)
    # <<<

# %%
# Check
llm.reset()
assert route("What is 17 * 23?") == "391"
assert llm.calls == 1, "the math branch shouldn't call the model again"
llm.reset()
assert "1859" in route("When was Big Ben built?")
assert llm.calls == 3, "classify + the chain's 2 calls"
assert route("Hi there!").startswith("Hello")
print("✓ Step 3")

# %% [markdown]
# ## Step 4: parallelization
#
# The chain above looks names up one after another. When subtasks don't depend on each other,
# run them **at the same time**: total time becomes the slowest call instead of the sum.
#
# Write `lookup_all(names)` returning `{name: year}`, using `ThreadPoolExecutor().map`.
# (Threads are fine here because the work is waiting, not computing. Real model calls are the same.)

# %%
def lookup_all(names):
    """Look up every name at once. Returns {name: year_text}."""
    # >>> TODO: run lookup on all names in parallel
    with ThreadPoolExecutor() as pool:
        return dict(zip(names, pool.map(lookup, names)))
    # <<<

# %%
# Check
names = ["Big Ben", "Eiffel Tower", "Golden Gate Bridge"]
start = time.perf_counter()
years = lookup_all(names)
elapsed = time.perf_counter() - start
assert years == {"Big Ben": "1859", "Eiffel Tower": "1889", "Golden Gate Bridge": "1937"}, years
assert elapsed < 2 * LATENCY, f"took {elapsed:.2f}s; one by one would be {len(names) * LATENCY:.1f}s"
facts = "\n".join(f"- {n}: {y}" for n, y in years.items())
answer = chat(ANSWER, f"Question: Which is the oldest?\nFacts:\n{facts}")
assert "Big Ben" in answer
print(f"✓ Step 4: {elapsed:.2f}s instead of {len(names) * LATENCY:.1f}s.", answer)

# %% [markdown]
# ## Step 5: reading the model's decision
#
# So far *code* decided every step. Now the model decides. Under the `REACT` prompt it replies in a
# fixed text format, which is the contract between the model and your loop:
#
# ```
# Thought: I need the year the Eiffel Tower was completed.
# Action: lookup[Eiffel Tower]
# ```
#
# or, when done,
#
# ```
# Thought: I have what I need.
# Final Answer: The Eiffel Tower was completed in 1889.
# ```
#
# Write `parse_action(text)`: return `("final", answer)` if there is a `Final Answer:`, otherwise
# `(tool, input)` from the `Action:` line, and raise `ValueError` if there is neither.
# (Real APIs return tool calls as structured JSON instead of text; the loop is the same.)

# %%
def parse_action(text):
    """("final", answer) or (tool_name, tool_input). ValueError if the reply has neither."""
    # >>> TODO: check for "Final Answer:" first, then "Action: tool[input]" (re.search is enough)
    m = re.search(r"Final Answer:\s*(.*)", text, re.S)
    if m:
        return "final", m.group(1).strip()
    m = re.search(r"Action:\s*(\w+)\s*\[(.*)\]", text)
    if m:
        return m.group(1), m.group(2).strip()
    raise ValueError(f"no Action or Final Answer in {text!r}")
    # <<<

# %%
# Check
assert parse_action("Thought: hmm\nAction: lookup[Eiffel Tower]") == ("lookup", "Eiffel Tower")
assert parse_action("Action:  calc[ 2 * (3 + 4) ]") == ("calc", "2 * (3 + 4)")
assert parse_action("Thought: done.\nFinal Answer: 42") == ("final", "42")
try:
    parse_action("I think the answer is 42.")
    raise AssertionError("should raise ValueError")
except ValueError:
    pass
print("✓ Step 5")

# %% [markdown]
# ## Step 6: running a tool safely
#
# The model will name tools that don't exist and pass inputs that break them. A tool error must not
# crash the agent: turn it into text and give it back to the model, which can then try something else.
#
# Write `run_tool(name, tool_input)`: return the tool's result as a string, or a string starting with
# `"Error:"` for an unknown tool or any exception.

# %%
def run_tool(name, tool_input):
    """Run TOOLS[name](tool_input). Never raises: problems come back as "Error: ..." text."""
    # >>> TODO: handle an unknown name, call the tool, turn exceptions into "Error: ..."
    if name not in TOOLS:
        return f"Error: unknown tool {name!r}. Available: {', '.join(TOOLS)}"
    try:
        return str(TOOLS[name](tool_input))
    except Exception as e:
        return f"Error: {e}"
    # <<<

# %%
# Check
assert run_tool("lookup", "Big Ben") == "1859"
assert run_tool("calc", "2 * 21") == "42"
for bad in [("lookup", "Atlantis"), ("search", "anything"), ("calc", "__import__('os')")]:
    out = run_tool(*bad)
    assert out.startswith("Error:"), f"run_tool{bad} returned {out!r}"
print("✓ Step 6:", run_tool("search", "x"))

# %% [markdown]
# ## Step 7: the agent loop (ReAct)
#
# Put it together. This loop is the core of every agent framework:
#
# 1. Start with `[system, user]` messages (system = `REACT`).
# 2. Call `llm`, append the reply as an `"assistant"` message, `parse_action` it.
# 3. On `"final"`, return the answer. Otherwise `run_tool` and append
#    `{"role": "tool", "content": "Observation: <result>"}`.
#    If the reply can't be parsed, append an `"Observation: Error: ..."` instead, so the model can fix it.
# 4. Repeat, but at most `max_steps` times. If the model never finishes, return `None`.
#
# Return `(answer, messages)` so you can inspect what happened.

# %%
def react(question, max_steps=6, system=REACT):
    """The agent loop. Returns (answer or None, messages)."""
    # >>> TODO: the loop above
    messages = [{"role": "system", "content": system}, {"role": "user", "content": question}]
    for _ in range(max_steps):
        reply = llm(messages)
        messages.append({"role": "assistant", "content": reply})
        try:
            kind, arg = parse_action(reply)
        except ValueError as e:
            messages.append({"role": "tool", "content": f"Observation: Error: {e}. Reply with an Action or a Final Answer."})
            continue
        if kind == "final":
            return arg, messages
        messages.append({"role": "tool", "content": f"Observation: {run_tool(kind, arg)}"})
    return None, messages
    # <<<

# %%
# Check
llm.reset()
answer, messages = react("Which is older, the Eiffel Tower or the Statue of Liberty?")
show(messages)
assert answer and "3 years" in answer, answer
assert llm.calls == 4, f"expected 4 model calls (3 actions + final), got {llm.calls}"

llm.reset()
answer, messages = react("When was Atlantis built?", max_steps=5)
assert answer is None, "Atlantis isn't in the data: the agent should give up"
assert llm.calls == 5, f"max_steps=5 should allow exactly 5 model calls, got {llm.calls}"
print("\n✓ Step 7: the agent answered, and max_steps stopped the runaway loop.")

# %% [markdown]
# Compare with step 2: the chain needed **2** model calls, the agent **4**, for the same question.
# The agent paid for its flexibility: nobody wrote the steps, so it can handle questions the chain
# can't (try `react("When was the Sydney Opera House built?")`), but its cost and path vary per question.
#
# ## Step 8: plan-and-execute
#
# A middle ground: one call writes the **whole plan**, then code runs it with no model calls in between.
# With the `PLAN` prompt the mock replies:
#
# ```
# E1 = lookup[Eiffel Tower]
# E2 = lookup[Statue of Liberty]
# E3 = calc[abs(E1 - E2)]
# ```
#
# Write `plan_and_execute(question)`:
#
# 1. `plan = chat(PLAN, question)`
# 2. For each line, match `E<n> = tool[input]`, replace earlier names (`E1`, `E2`...) in the input with
#    their results (`re.sub(r"\bE\d+\b", ...)`), `run_tool`, store the result under its name.
# 3. `chat(ANSWER, ...)` with the question and one fact per step, e.g. `- E1 = lookup[Eiffel Tower] -> 1889`.

# %%
def plan_and_execute(question):
    """One planning call, code runs the plan, one answer call."""
    # >>> TODO: plan, execute each step with substitution, answer
    plan = chat(PLAN, question)
    results, facts = {}, []
    for line in plan.splitlines():
        m = re.match(r"\s*(E\d+)\s*=\s*(\w+)\[(.*)\]\s*$", line)
        if not m:
            continue
        name, tool_name, tool_input = m.groups()
        tool_input = re.sub(r"\bE\d+\b", lambda r: results[r.group()], tool_input)
        results[name] = run_tool(tool_name, tool_input)
        facts.append(f"- {line.strip()} -> {results[name]}")
    return chat(ANSWER, f"Question: {question}\nFacts:\n" + "\n".join(facts))
    # <<<

# %%
# Check
llm.reset()
answer = plan_and_execute("Which is older, the Eiffel Tower or the Statue of Liberty?")
assert "3 years" in answer, answer
assert llm.calls == 2, f"plan + answer = 2 model calls, got {llm.calls}"
print("✓ Step 8:", answer)

# %% [markdown]
# The catch: the plan is fixed before any tool runs, so it can't react to surprises.
# Production versions add a **re-plan** step: on a tool error, send the plan, the results so far
# and the error back to the planner.
#
# ## Step 9: Reflexion
#
# Some tasks fail in ways a check can catch. Reflexion: **attempt → evaluate → reflect → retry**,
# with the lessons kept in memory (text added to the system prompt).
#
# The question: *"How many years apart were the Statue of Liberty and the Eiffel Tower built?"*
# The mock agent makes a slip on its first try (run the next cell). The evaluator `check_answer` is plain
# code. Write `reflexion(question, max_attempts=3)`:
#
# 1. Build the system prompt: `REACT`, plus, if there are lessons,
#    `"\n\nReflections:\n"` and one `"- lesson"` line per lesson.
# 2. `answer, _ = react(question, system=system)`
# 3. If `check_answer(answer)` returns `None`, return `(answer, attempt_number, reflections)`.
# 4. Otherwise ask `chat(REFLECT, ...)` (include the question, the answer and the problem) for a lesson,
#    append it to `reflections`, and try again. After `max_attempts`, return `(None, max_attempts, reflections)`.

# %%
def check_answer(answer):
    """The evaluator. None if the answer passes, otherwise what is wrong."""
    if answer is None:
        return "no answer within max_steps"
    if any(float(x) < 0 for x in re.findall(r"-?\d+(?:\.\d+)?", answer)):
        return "the answer contains a negative number, but a gap in years can't be negative"
    return None


QUESTION = "How many years apart were the Statue of Liberty and the Eiffel Tower built?"
first, _ = react(QUESTION)
print("Plain ReAct:", first)
print("Evaluator:  ", check_answer(first))

# %%
def reflexion(question, max_attempts=3):
    """Attempt, evaluate, reflect, retry. Returns (answer or None, attempts, reflections)."""
    # >>> TODO: the four steps above
    reflections = []
    for attempt in range(1, max_attempts + 1):
        system = REACT
        if reflections:
            system += "\n\nReflections:\n" + "\n".join(f"- {r}" for r in reflections)
        answer, _ = react(question, system=system)
        problem = check_answer(answer)
        if problem is None:
            return answer, attempt, reflections
        reflections.append(chat(REFLECT, f"Question: {question}\nYour answer: {answer}\nProblem: {problem}"))
    return None, max_attempts, reflections
    # <<<

# %%
# Check
answer, attempts, reflections = reflexion(QUESTION)
assert answer and "3 years" in answer and "-" not in answer, answer
assert attempts == 2, f"expected success on attempt 2, got {attempts}"
assert len(reflections) == 1
print("✓ Step 9:", answer)
print("Lesson learned:", reflections[0])

# %% [markdown]
# No weights changed: the "learning" is one line of text in the prompt. It is cheap, and it only works
# as well as the evaluator. With no reliable check, there is nothing to reflect on.
#
# ## Wrap-up: the same question, three ways

# %%
q = "Which is older, the Eiffel Tower or the Statue of Liberty?"
for label, run in [("Prompt chain", chain), ("ReAct agent", lambda q: react(q)[0]), ("Plan-and-execute", plan_and_execute)]:
    llm.reset()
    start = time.perf_counter()
    answer = run(q)
    print(f"{label:17} {llm.calls} model calls  {time.perf_counter() - start:.1f}s  {answer}")

# %% [markdown]
# **Takeaway:** start with the simplest pattern that handles your inputs, and move toward the agent end
# only when fixed steps can't. Each move buys flexibility and costs predictability, money and ease of debugging.
#
# **Going further (no checks):**
#
# - *Orchestrator-workers:* like step 4, but the list of subtasks comes from a model call. Write a fake
#   orchestrator that returns a JSON list of landmark names, and fan out over it with `lookup_all`.
# - *Voting:* call the same classifier 5 times in parallel and take the majority label.
# - Make the agent's loop robust: what if the model repeats the same failing action? Detect it and stop early.
