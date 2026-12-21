"""Structure guards for moving code between modules without changing what it does.

Each test reads the source (ast) or the live modules, never the behaviour: the behaviour is the
rest of the suite's job. Written before the refactor, passing on the tree it started from, so a
move that breaks one of these rules fails here and names the rule.
"""
import ast
import functools
import importlib
from pathlib import Path

from test_layers import imported

ROOT = Path(__file__).resolve().parents[1] / "src" / "kenloop"
TESTS = Path(__file__).resolve().parent


def _modules() -> dict:
    out = {}
    for f in sorted(ROOT.rglob("*.py")):
        rel = f.relative_to(ROOT.parent).with_suffix("")
        name = ".".join(rel.parts)
        if name.endswith(".__init__"):
            name = name[: -len(".__init__")]
        out[name] = f
    return out


def _graph() -> dict:
    mods = _modules()
    graph = {}
    for name, f in mods.items():
        edges = set()
        for target in imported(f, name):
            while target not in mods and "." in target:
                target = target.rsplit(".", 1)[0]
            if target in mods and target != name and target != "kenloop":
                edges.add(target)
        graph[name] = edges
    return graph


def _cycles(graph: dict) -> set:
    """Strongly connected components with more than one module (Tarjan, iterative)."""
    index, low, on, stack, out = {}, {}, set(), [], set()
    counter = 0
    for root in graph:
        if root in index:
            continue
        work = [(root, iter(sorted(graph[root])))]
        index[root] = low[root] = counter
        counter += 1
        stack.append(root)
        on.add(root)
        while work:
            v, it = work[-1]
            w = next(it, None)
            if w is not None:
                if w not in index:
                    index[w] = low[w] = counter
                    counter += 1
                    stack.append(w)
                    on.add(w)
                    work.append((w, iter(sorted(graph[w]))))
                elif w in on:
                    low[v] = min(low[v], index[w])
                continue
            work.pop()
            if work:
                low[work[-1][0]] = min(low[work[-1][0]], low[v])
            if low[v] == index[v]:
                comp = set()
                while True:
                    w = stack.pop()
                    on.discard(w)
                    comp.add(w)
                    if w == v:
                        break
                if len(comp) > 1:
                    out.add(frozenset(comp))
    return out


# Import cycles allowed while the refactor removes them. A listed cycle that no longer exists fails
# the test, so this only shrinks (the pattern of test_layers.STILL_CUTTING).
CYCLES_STILL_CUTTING: set = set()  # empty since 313.m1 (2026-12-07): no import cycle left


def test_no_new_import_cycle():
    """Lazy imports inside functions count: a cycle that only closes at call time is still a cycle."""
    found = _cycles(_graph())
    new = found - CYCLES_STILL_CUTTING
    gone = CYCLES_STILL_CUTTING - found
    assert not new, f"new import cycle(s): {[sorted(c) for c in new]}"
    assert not gone, f"cycle(s) removed: take them off CYCLES_STILL_CUTTING: {[sorted(c) for c in gone]}"


def test_the_cycle_finder_sees_a_lazy_cycle():
    graph = {"a": {"b"}, "b": {"c"}, "c": {"a"}, "d": {"a"}}
    assert _cycles(graph) == {frozenset({"a", "b", "c"})}
    assert _cycles({"a": {"b"}, "b": set()}) == set()


@functools.lru_cache(maxsize=None)
def _parse(path: Path):
    return ast.parse(path.read_text(encoding="utf-8"))


def _defined(path: Path) -> set:
    """Names a module defines at top level (def, class, assignment), not names it imports."""
    out = set()
    for node in _parse(path).body:
        if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef)):
            out.add(node.name)
        elif isinstance(node, ast.Assign):
            out |= {t.id for t in node.targets if isinstance(t, ast.Name)}
        elif isinstance(node, ast.AnnAssign) and isinstance(node.target, ast.Name):
            out.add(node.target.id)
    return out


def test_every_facade_name_has_one_owner():
    """learn's __getattr__ serves `learn.x` from the first split module that holds x. A name two split
    modules define would resolve to whichever is listed first, silently; a name learn defines itself
    never reaches the facade. Each facade name must be defined in exactly one module, and learn.x
    must be that module's object."""
    from kenloop.core import learn as L
    mods = _modules()
    own = _defined(mods["kenloop.core.learn"])
    owners = {}
    for m in L._SPLIT:
        for name in _defined(mods[f"kenloop.core.{m}"]):
            if not name.startswith("__"):
                owners.setdefault(name, []).append(m)
    shared = {n: ms for n, ms in owners.items() if len(ms) > 1 and n not in own}
    assert not shared, f"defined in two split modules, the facade picks one silently: {shared}"
    for name, (m,) in ((n, ms) for n, ms in owners.items() if len(ms) == 1 and n not in own):
        mod = importlib.import_module(f"kenloop.core.{m}")
        assert getattr(L, name) is getattr(mod, name), f"learn.{name} is not {m}.{name}"


def test_split_modules_point_back_only_at_learn_through_the_facade():
    """The split modules import learn (for its own names); learn reaches them only through the facade,
    never by a module-level import, or the facade's lazy resolution would be a real cycle at import."""
    from kenloop.core import learn as L
    tree = ast.parse((ROOT / "core" / "learn.py").read_text(encoding="utf-8"))
    top = set()
    for node in tree.body:
        if isinstance(node, ast.ImportFrom):
            top |= {a.name for a in node.names}
        elif isinstance(node, ast.Import):
            top |= {a.name.rsplit(".", 1)[-1] for a in node.names}
    assert not top & set(L._SPLIT), f"learn imports a split module at top level: {top & set(L._SPLIT)}"


def _aliases(tree) -> dict:
    """alias -> dotted kenloop module, from a test file's imports."""
    out = {}
    for node in ast.walk(tree):
        if isinstance(node, ast.ImportFrom) and (node.module or "").startswith("kenloop"):
            for a in node.names:
                out[a.asname or a.name] = f"{node.module}.{a.name}"
        elif isinstance(node, ast.Import):
            for a in node.names:
                if a.name.startswith("kenloop") and a.asname:
                    out[a.asname] = a.name
    return out


def _patches():
    """(test file, module, name) for every monkeypatch.setattr(ALIAS, "name", ...) on a kenloop module."""
    mods = _modules()
    for f in sorted(TESTS.glob("test_*.py")):
        tree = ast.parse(f.read_text(encoding="utf-8"))
        alias = _aliases(tree)
        for node in ast.walk(tree):
            if not (isinstance(node, ast.Call) and isinstance(node.func, ast.Attribute)
                    and node.func.attr == "setattr" and len(node.args) >= 2):
                continue
            target, name = node.args[0], node.args[1]
            if not (isinstance(target, ast.Name) and isinstance(name, ast.Constant)
                    and isinstance(name.value, str)):
                continue
            module = alias.get(target.id)
            if module in mods:
                yield f.name, module, name.value


def _bypasses(module: str, name: str, mods: dict) -> list:
    """Source references to `name` that do not look it up in `module`'s globals at call time: a
    from-import of it in any other module (from wherever: the importer then holds its own reference)."""
    out = []
    for m, f in mods.items():
        if m == module:
            continue  # the patched module's own imports and bare uses read its (patched) globals
        for node in ast.walk(_parse(f)):
            if isinstance(node, ast.ImportFrom) and any(a.name == name for a in node.names):
                out.append(f"{m}:{node.lineno} from-imports {name}")
    return out


def test_a_patch_reaches_every_caller():
    """A patch replaces the name in one module's globals; it changes behaviour only where callers look
    the name up there at call time (`L.x(...)`, or a bare `x(...)` inside that module). A caller that
    from-imported it holds its own reference, and a patched name that is no longer defined in, or
    re-exported through, the patched module misses the code: the test then passes against the real
    function. So a moved name moves its patch target in the same commit, and this test says which."""
    mods = _modules()
    found = sorted(set(_patches()))
    assert len(found) >= 20, f"the patch scan found only {len(found)} patches: is it still reading the tests?"
    problems = []
    for t, m, n in found:
        mod = importlib.import_module(m)
        if n not in vars(mod) and n not in _defined(mods[m]):
            try:
                getattr(mod, n)
            except AttributeError:
                problems.append(f"{t}: {m}.{n} does not exist")
                continue
        problems += [f"{t}: {m}.{n} bypassed by {b}" for b in _bypasses(m, n, mods)]
        definers = [d for d, f in mods.items() if n in _defined(f)]
        if m not in definers:
            # served from elsewhere (a facade or re-export): the definer's own bare calls bypass the patch
            for d in definers:
                tree = _parse(mods[d])
                calls = [x.lineno for x in ast.walk(tree) if isinstance(x, ast.Name) and x.id == n
                         and isinstance(getattr(x, "ctx", None), ast.Load)]
                problems += [f"{t}: {m}.{n} bypassed by {d}:{ln} (bare call in its defining module)" for ln in calls]
    assert not problems, "patch does not reach every caller: " + "; ".join(problems)


RULE_ORDER = ["empty", "integrity", "deadline", "exam-date", "practice", "reviews", "recheck", "continue", "onramp", "question",
              "graduation", "role", "fresh", "study", "seed", "score", "fallback"]


def test_rule_order_is_frozen():
    """`next` takes the first rule that fires, so the order is behaviour. Moving rules onto the
    modules seam (`after` anchors) must reproduce it exactly; two rules sharing one anchor reverse."""
    from kenloop import loop
    assert [n for n, _f in loop.ordered_rules()] == RULE_ORDER
