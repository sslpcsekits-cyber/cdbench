"""LL(1) predictive parsing table and table-driven parser (ALSU Alg. 4.31, 4.34)."""
from __future__ import annotations

from dataclasses import dataclass, field

from .analysis import first_of_seq, first_sets, follow_sets
from .grammar import EPS, END, Grammar


@dataclass
class LL1Table:
    grammar: Grammar
    table: dict[tuple[str, str], list[int]] = field(default_factory=dict)

    @property
    def conflicts(self) -> dict[tuple[str, str], list[int]]:
        return {k: v for k, v in self.table.items() if len(v) > 1}

    @property
    def is_ll1(self) -> bool:
        return not self.conflicts

    def columns(self) -> list[str]:
        return self.grammar.terminals + [END]


def ll1_table(g: Grammar) -> LL1Table:
    F = first_sets(g)
    W = follow_sets(g, F)
    t = LL1Table(g)
    for i, (A, rhs) in enumerate(g.productions):
        fa = first_of_seq(g, rhs, F)
        targets = fa - {EPS}
        if EPS in fa:
            targets |= W[A]
        for a in targets:
            cell = t.table.setdefault((A, a), [])
            if i not in cell:
                cell.append(i)
    return t


def ll1_parse(t: LL1Table, tokens: list[str], max_steps: int = 10_000):
    """Run the predictive parser. Returns (accepted, trace).

    trace rows: (stack_top_right, remaining_input, action)
    Uses the first entry of a conflicting cell.
    """
    g = t.grammar
    stack = [END, g.start]
    inp = list(tokens) + [END]
    pos = 0
    trace = []
    for _ in range(max_steps):
        X, a = stack[-1], inp[pos]
        row = (" ".join(stack), " ".join(inp[pos:]))
        if X == END and a == END:
            trace.append(row + ("accept",))
            return True, trace
        if X == a:
            trace.append(row + (f"match {a}",))
            stack.pop()
            pos += 1
        elif not g.is_nonterminal(X):
            trace.append(row + ("error",))
            return False, trace
        elif (X, a) not in t.table:
            trace.append(row + ("error",))
            return False, trace
        else:
            p = t.table[(X, a)][0]
            trace.append(row + (f"output {g.production_str(p)}",))
            stack.pop()
            stack.extend(reversed(g.productions[p][1]))
    raise RuntimeError("step limit exceeded")
