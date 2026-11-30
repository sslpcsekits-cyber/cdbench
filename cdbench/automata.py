"""Regular expressions -> NFA (Thompson) -> DFA (subset construction) -> minimal DFA.

ALSU §3.7. Regex syntax: single-character symbols; operators | * + ? and
parentheses; concatenation is implicit; ε denotes the empty string.
Example:  (a|b)*abb
"""
from __future__ import annotations

from dataclasses import dataclass, field

EPS = "ε"
_OPS = set("|*+?()")

# --------------------------------------------------------------------- regex AST


def parse_regex(s: str):
    s = s.replace(" ", "")
    pos = 0

    def peek():
        return s[pos] if pos < len(s) else None

    def alt():
        nonlocal pos
        node = concat()
        while peek() == "|":
            pos += 1
            node = ("alt", node, concat())
        return node

    def concat():
        parts = []
        while peek() is not None and peek() not in "|)":
            parts.append(repeat())
        if not parts:
            return ("eps",)
        node = parts[0]
        for p in parts[1:]:
            node = ("cat", node, p)
        return node

    def repeat():
        nonlocal pos
        node = atom()
        while peek() in ("*", "+", "?"):
            node = ({"*": "star", "+": "plus", "?": "opt"}[peek()], node)
            pos += 1
        return node

    def atom():
        nonlocal pos
        c = peek()
        if c == "(":
            pos += 1
            node = alt()
            if peek() != ")":
                raise ValueError(f"missing ')' in {s!r}")
            pos += 1
            return node
        if c is None or c in _OPS:
            raise ValueError(f"unexpected {c!r} at {pos} in {s!r}")
        pos += 1
        return ("eps",) if c == EPS else ("sym", c)

    tree = alt()
    if pos != len(s):
        raise ValueError(f"trailing input at {pos} in {s!r}")
    return tree

# --------------------------------------------------------------------------- NFA


@dataclass
class NFA:
    start: int
    accept: int
    trans: list[dict] = field(default_factory=list)   # state -> {symbol|None: set}

    @property
    def n_states(self) -> int:
        return len(self.trans)

    @property
    def alphabet(self) -> list[str]:
        return sorted({a for t in self.trans for a in t if a is not None})

    def eps_closure(self, states):
        out, stack = set(states), list(states)
        while stack:
            q = stack.pop()
            for r in self.trans[q].get(None, ()):
                if r not in out:
                    out.add(r)
                    stack.append(r)
        return frozenset(out)

    def move(self, states, a):
        return {r for q in states for r in self.trans[q].get(a, ())}


def thompson(regex: str) -> NFA:
    """McNaughton–Yamada–Thompson construction (ALSU Alg. 3.23)."""
    trans: list[dict] = []

    def new():
        trans.append({})
        return len(trans) - 1

    def edge(p, a, q):
        trans[p].setdefault(a, set()).add(q)

    def build(n):
        k = n[0]
        if k == "sym" or k == "eps":
            i, f = new(), new()
            edge(i, n[1] if k == "sym" else None, f)
            return i, f
        if k == "cat":
            i1, f1 = build(n[1])
            i2, f2 = build(n[2])
            # merge f1 with i2 (textbook: accepting state of N(s) becomes start of N(t))
            trans[f1] = trans[i2]
            trans[i2] = {"__dead__": set()}
            _redirect(trans, i2, f1)
            return i1, f2
        if k == "alt":
            i = new()
            i1, f1 = build(n[1])
            i2, f2 = build(n[2])
            f = new()
            edge(i, None, i1); edge(i, None, i2)
            edge(f1, None, f); edge(f2, None, f)
            return i, f
        if k in ("star", "plus", "opt"):
            i = new()
            i1, f1 = build(n[1])
            f = new()
            edge(i, None, i1); edge(f1, None, f)
            if k in ("star", "opt"):
                edge(i, None, f)
            if k in ("star", "plus"):
                edge(f1, None, i1)
            return i, f
        raise ValueError(k)

    i, f = build(parse_regex(regex))
    return _compact(NFA(i, f, trans))


def _redirect(trans, old, new):
    for t in trans:
        for a, tgts in t.items():
            if old in tgts:
                tgts.discard(old)
                tgts.add(new)


def _compact(nfa: NFA) -> NFA:
    """Drop the placeholder states left by concatenation merging; renumber in BFS order."""
    order, seen = [], {nfa.start}
    queue = [nfa.start]
    while queue:
        q = queue.pop(0)
        order.append(q)
        for a in sorted(nfa.trans[q], key=lambda x: (x is not None, str(x))):
            for r in sorted(nfa.trans[q][a]):
                if r not in seen:
                    seen.add(r)
                    queue.append(r)
    ren = {q: i for i, q in enumerate(order)}
    trans = [{a: {ren[r] for r in tg} for a, tg in nfa.trans[q].items() if a != "__dead__"} for q in order]
    return NFA(ren[nfa.start], ren[nfa.accept], trans)

# --------------------------------------------------------------------------- DFA


@dataclass
class DFA:
    alphabet: list[str]
    n_states: int
    start: int
    accepting: set[int]
    trans: dict[tuple[int, str], int]
    subsets: list[frozenset] | None = None    # NFA states behind each DFA state

    def accepts(self, w: str) -> bool:
        q = self.start
        for c in w:
            q = self.trans.get((q, c))
            if q is None:
                return False
        return q in self.accepting

    def completed(self) -> "DFA":
        """Add an explicit dead state so every transition is defined."""
        missing = [(q, a) for q in range(self.n_states) for a in self.alphabet if (q, a) not in self.trans]
        if not missing:
            return self
        dead = self.n_states
        t = dict(self.trans)
        for q, a in missing:
            t[(q, a)] = dead
        for a in self.alphabet:
            t[(dead, a)] = dead
        return DFA(self.alphabet, self.n_states + 1, self.start, set(self.accepting), t)


def subset_construction(nfa: NFA) -> DFA:
    """ALSU Alg. 3.20. The empty set is not a DFA state (partial DFA, as in textbooks)."""
    sigma = nfa.alphabet
    D0 = nfa.eps_closure({nfa.start})
    states, index, trans = [D0], {D0: 0}, {}
    k = 0
    while k < len(states):
        T = states[k]
        for a in sigma:
            U = nfa.eps_closure(nfa.move(T, a))
            if not U:
                continue
            if U not in index:
                index[U] = len(states)
                states.append(U)
            trans[(k, a)] = index[U]
        k += 1
    acc = {i for i, S in enumerate(states) if nfa.accept in S}
    return DFA(sigma, len(states), 0, acc, trans, states)


def minimize(dfa: DFA) -> DFA:
    """Partition refinement (ALSU Alg. 3.39). Unreachable and dead states are removed,
    so the result is the minimal *partial* DFA, whose state count matches textbook answers."""
    d = dfa.completed()
    # reachable
    reach, stack = {d.start}, [d.start]
    while stack:
        q = stack.pop()
        for a in d.alphabet:
            r = d.trans[(q, a)]
            if r not in reach:
                reach.add(r)
                stack.append(r)
    Q = sorted(reach)
    part = {q: (q in d.accepting) for q in Q}
    while True:
        sig = {q: (part[q],) + tuple(part[d.trans[(q, a)]] for a in d.alphabet) for q in Q}
        ids: dict = {}
        new = {q: ids.setdefault(sig[q], len(ids)) for q in Q}
        if len(set(new.values())) == len(set(part.values())):
            part = new
            break
        part = new
    # live classes: those from which an accepting class is reachable
    cls_acc = {part[q] for q in Q if q in d.accepting}
    edges: dict[int, set] = {}
    for q in Q:
        for a in d.alphabet:
            edges.setdefault(part[d.trans[(q, a)]], set()).add(part[q])
    live, stack = set(cls_acc), list(cls_acc)
    while stack:
        c = stack.pop()
        for p in edges.get(c, ()):
            if p not in live:
                live.add(p)
                stack.append(p)
    # renumber in BFS order from start
    start_c = part[d.start]
    rep = {}
    for q in Q:
        rep.setdefault(part[q], q)
    order, seen, queue = [], {start_c}, [start_c]
    while queue:
        c = queue.pop(0)
        order.append(c)
        for a in d.alphabet:
            c2 = part[d.trans[(rep[c], a)]]
            if c2 in live and c2 not in seen:
                seen.add(c2)
                queue.append(c2)
    ren = {c: i for i, c in enumerate(order)}
    trans = {}
    for c in order:
        for a in d.alphabet:
            c2 = part[d.trans[(rep[c], a)]]
            if c2 in ren:
                trans[(ren[c], a)] = ren[c2]
    acc = {ren[c] for c in order if c in cls_acc}
    if start_c not in live:          # empty language
        return DFA(d.alphabet, 1, 0, set(), {})
    return DFA(d.alphabet, len(order), 0, acc, trans)


def regex_to_min_dfa(regex: str) -> DFA:
    return minimize(subset_construction(thompson(regex)))


def equivalent(d1: DFA, d2: DFA) -> tuple[bool, str | None]:
    """Language equivalence by product search. Returns (equal, shortest counterexample)."""
    sigma = sorted(set(d1.alphabet) | set(d2.alphabet))
    a = DFA(sigma, d1.n_states, d1.start, d1.accepting, d1.trans).completed()
    b = DFA(sigma, d2.n_states, d2.start, d2.accepting, d2.trans).completed()
    start = (a.start, b.start)
    seen = {start: ""}
    queue = [start]
    while queue:
        p, q = queue.pop(0)
        w = seen[(p, q)]
        if (p in a.accepting) != (q in b.accepting):
            return False, w
        for c in sigma:
            nxt = (a.trans[(p, c)], b.trans[(q, c)])
            if nxt not in seen:
                seen[nxt] = w + c
                queue.append(nxt)
    return True, None
