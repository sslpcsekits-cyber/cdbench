"""LR(0), SLR(1), canonical LR(1) and LALR(1) automata and parsing tables.

Follows ALSU §4.6–4.7. States are numbered in breadth-first order from I0,
taking GOTO symbols in the order they first appear after a dot, which gives
the same numbering as the dragon book for its standard examples.

Items:  LR(0) item = (prod_index, dot)
        LR(1) item = (prod_index, dot, lookahead)
Production 0 of the augmented grammar is S' -> S.
"""
from __future__ import annotations

from dataclasses import dataclass, field

from .analysis import EPS, first_of_seq, first_sets, follow_sets
from .grammar import END, Grammar

# ----------------------------------------------------------------- automata


@dataclass
class LRAutomaton:
    grammar: Grammar                     # augmented grammar
    kind: str                            # "LR0" or "LR1" or "LALR"
    states: list[tuple]                  # each state: ordered tuple of items
    goto: dict[tuple[int, str], int]

    def kernel(self, i: int):
        return tuple(it for it in self.states[i] if it[1] > 0 or it[0] == 0)

    def item_str(self, it) -> str:
        lhs, rhs = self.grammar.productions[it[0]]
        body = list(rhs)
        body.insert(it[1], "•")
        s = f"{lhs} -> {' '.join(body)}"
        if len(it) == 3:
            s += f", {it[2]}"
        return s


def _closure0(g: Grammar, items):
    out = list(dict.fromkeys(items))
    seen = set(out)
    i = 0
    while i < len(out):
        p, d = out[i]
        rhs = g.productions[p][1]
        if d < len(rhs) and g.is_nonterminal(rhs[d]):
            for q, (lhs, _) in enumerate(g.productions):
                if lhs == rhs[d] and (q, 0) not in seen:
                    seen.add((q, 0))
                    out.append((q, 0))
        i += 1
    return tuple(out)


def _closure1(g: Grammar, items, F):
    out = list(dict.fromkeys(items))
    seen = set(out)
    i = 0
    while i < len(out):
        p, d, a = out[i]
        rhs = g.productions[p][1]
        if d < len(rhs) and g.is_nonterminal(rhs[d]):
            la = first_of_seq(g, rhs[d + 1:] + (a,), F)
            la.discard(EPS)
            order = g.terminals + [END]
            for q, (lhs, _) in enumerate(g.productions):
                if lhs != rhs[d]:
                    continue
                for b in order:
                    if b in la and (q, 0, b) not in seen:
                        seen.add((q, 0, b))
                        out.append((q, 0, b))
        i += 1
    return tuple(out)


def _build(g: Grammar, start_items, closure, kind):
    I0 = closure(start_items)
    states = [I0]
    index = {frozenset(I0): 0}
    goto: dict[tuple[int, str], int] = {}
    k = 0
    while k < len(states):
        I = states[k]
        symbols = []
        for it in I:
            rhs = g.productions[it[0]][1]
            if it[1] < len(rhs) and rhs[it[1]] not in symbols:
                symbols.append(rhs[it[1]])
        for X in symbols:
            moved = [(it[0], it[1] + 1) + tuple(it[2:]) for it in I
                     if it[1] < len(g.productions[it[0]][1]) and g.productions[it[0]][1][it[1]] == X]
            J = closure(moved)
            key = frozenset(J)
            if key not in index:
                index[key] = len(states)
                states.append(J)
            goto[(k, X)] = index[key]
        k += 1
    return LRAutomaton(g, kind, states, goto)


def lr0_automaton(g: Grammar) -> LRAutomaton:
    ga = g.augmented()
    return _build(ga, [(0, 0)], lambda its: _closure0(ga, its), "LR0")


def lr1_automaton(g: Grammar) -> LRAutomaton:
    ga = g.augmented()
    F = first_sets(ga)
    return _build(ga, [(0, 0, END)], lambda its: _closure1(ga, its, F), "LR1")


def lalr_automaton(g: Grammar) -> LRAutomaton:
    """Merge LR(1) states with identical cores (ALSU Alg. 4.59)."""
    A = lr1_automaton(g)
    core_of = [frozenset((p, d) for p, d, _ in I) for I in A.states]
    new_index: dict[frozenset, int] = {}
    mapping = []
    for c in core_of:
        if c not in new_index:
            new_index[c] = len(new_index)
        mapping.append(new_index[c])
    merged: list[list] = [[] for _ in new_index]
    for i, I in enumerate(A.states):
        tgt = merged[mapping[i]]
        for it in I:
            if it not in tgt:
                tgt.append(it)
    goto = {(mapping[i], X): mapping[j] for (i, X), j in A.goto.items()}
    out = LRAutomaton(A.grammar, "LALR", [tuple(s) for s in merged], goto)
    out.lr1_to_lalr = mapping  # type: ignore[attr-defined]
    return out

# -------------------------------------------------------------------- tables


@dataclass
class LRTable:
    automaton: LRAutomaton
    method: str                                         # LR0 / SLR / CLR / LALR
    action: dict[tuple[int, str], list[tuple]] = field(default_factory=dict)
    goto: dict[tuple[int, str], int] = field(default_factory=dict)

    @property
    def grammar(self) -> Grammar:
        return self.automaton.grammar

    @property
    def n_states(self) -> int:
        return len(self.automaton.states)

    @property
    def conflicts(self) -> list[dict]:
        out = []
        for (s, a), acts in sorted(self.action.items(), key=lambda kv: (kv[0][0], str(kv[0][1]))):
            if len(acts) > 1:
                kinds = sorted({x[0] for x in acts})
                n_reduce = sum(1 for x in acts if x[0] == "r")
                kind = "shift/reduce" if "s" in kinds else "reduce/reduce"
                if "s" in kinds and n_reduce > 1:
                    kind = "shift/reduce+reduce/reduce"
                out.append({"state": s, "symbol": a, "type": kind, "actions": acts})
        return out

    @property
    def is_conflict_free(self) -> bool:
        return not self.conflicts

    @staticmethod
    def fmt(act) -> str:
        if act[0] == "s":
            return f"s{act[1]}"
        if act[0] == "r":
            return f"r{act[1]}"
        return "acc"


def _add(action, key, act):
    cell = action.setdefault(key, [])
    if act not in cell:
        cell.append(act)


def _table(A: LRAutomaton, method: str, reduce_on) -> LRTable:
    g = A.grammar
    t = LRTable(A, method)
    for (i, X), j in A.goto.items():
        if g.is_nonterminal(X):
            t.goto[(i, X)] = j
        else:
            _add(t.action, (i, X), ("s", j))
    for i, I in enumerate(A.states):
        for it in I:
            p, d = it[0], it[1]
            if d == len(g.productions[p][1]):
                if p == 0:
                    _add(t.action, (i, END), ("acc",))
                else:
                    for a in reduce_on(it):
                        _add(t.action, (i, a), ("r", p))
    return t


def lr0_table(g: Grammar) -> LRTable:
    A = lr0_automaton(g)
    cols = A.grammar.terminals + [END]
    return _table(A, "LR0", lambda it: cols)


def slr_table(g: Grammar) -> LRTable:
    A = lr0_automaton(g)
    W = follow_sets(A.grammar)
    return _table(A, "SLR", lambda it: sorted(W[A.grammar.productions[it[0]][0]]))


def clr_table(g: Grammar) -> LRTable:
    return _table(lr1_automaton(g), "CLR", lambda it: [it[2]])


def lalr_table(g: Grammar) -> LRTable:
    return _table(lalr_automaton(g), "LALR", lambda it: [it[2]])

# -------------------------------------------------------------------- parser


def lr_parse(t: LRTable, tokens: list[str], max_steps: int = 10_000):
    """Shift-reduce parse. Returns (accepted, trace). Uses first action on conflict."""
    g = t.grammar
    stack = [0]
    syms: list[str] = []
    inp = list(tokens) + [END]
    pos = 0
    trace = []
    for _ in range(max_steps):
        s, a = stack[-1], inp[pos]
        row = (" ".join(map(str, stack)), " ".join(syms), " ".join(inp[pos:]))
        acts = t.action.get((s, a))
        if not acts:
            trace.append(row + ("error",))
            return False, trace
        act = acts[0]
        if act[0] == "s":
            trace.append(row + (f"shift {act[1]}",))
            stack.append(act[1])
            syms.append(a)
            pos += 1
        elif act[0] == "r":
            lhs, rhs = g.productions[act[1]]
            trace.append(row + (f"reduce by {g.production_str(act[1])}",))
            if rhs:
                del stack[-len(rhs):]
                del syms[-len(rhs):]
            nxt = t.goto.get((stack[-1], lhs))
            if nxt is None:
                trace.append(row + ("error",))
                return False, trace
            stack.append(nxt)
            syms.append(lhs)
        else:
            trace.append(row + ("accept",))
            return True, trace
    raise RuntimeError("step limit exceeded")


def classify(g: Grammar) -> dict[str, bool]:
    """Which deterministic parser classes accept this grammar (with no conflicts)."""
    from .ll1 import ll1_table
    return {
        "LL1": ll1_table(g).is_ll1,
        "LR0": lr0_table(g).is_conflict_free,
        "SLR": slr_table(g).is_conflict_free,
        "LALR": lalr_table(g).is_conflict_free,
        "CLR": clr_table(g).is_conflict_free,
    }
