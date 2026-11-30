"""Textbook-style rendering of solver output as Markdown (answer keys, handouts, prompts)."""
from __future__ import annotations

from .analysis import first_sets, follow_sets
from .grammar import EPS, END, Grammar
from .ll1 import LL1Table
from .lr import LRAutomaton, LRTable


def _set(s) -> str:
    order = sorted(s, key=lambda x: (x == EPS, x == END, x))
    return "{ " + ", ".join(order) + " }"


def numbered_productions(g: Grammar) -> str:
    return "\n".join(f"({i}) {g.production_str(i)}" for i in range(len(g.productions)))


def first_follow_md(g: Grammar) -> str:
    F = first_sets(g)
    W = follow_sets(g, F)
    rows = ["| Nonterminal | FIRST | FOLLOW |", "|---|---|---|"]
    rows += [f"| {A} | {_set(F[A])} | {_set(W[A])} |" for A in g.nonterminals]
    return "\n".join(rows)


def ll1_md(t: LL1Table) -> str:
    g, cols = t.grammar, t.columns()
    rows = ["| M | " + " | ".join(cols) + " |", "|---" * (len(cols) + 1) + "|"]
    for A in g.nonterminals:
        cells = []
        for a in cols:
            ps = t.table.get((A, a), [])
            cells.append(" ; ".join(g.production_str(p) for p in ps))
        rows.append(f"| {A} | " + " | ".join(cells) + " |")
    return "\n".join(rows)


def items_md(A: LRAutomaton, kernel_only: bool = False) -> str:
    out = []
    for i, I in enumerate(A.states):
        items = A.kernel(i) if kernel_only else I
        if len(I[0]) == 3:            # LR(1): group lookaheads as in the textbook
            grouped: dict = {}
            for p, d, a in items:
                grouped.setdefault((p, d), []).append(a)
            lines = [f"{A.item_str((p, d))}, {'/'.join(las)}" for (p, d), las in grouped.items()]
        else:
            lines = [A.item_str(it) for it in items]
        gotos = [f"{X}→I{j}" for (k, X), j in A.goto.items() if k == i]
        out.append(f"**I{i}**" + (f"  (goto: {', '.join(gotos)})" if gotos else "") + "\n"
                   + "\n".join(f"    {l}" for l in lines))
    return "\n\n".join(out)


def lr_md(t: LRTable) -> str:
    g = t.grammar
    terms = g.terminals + [END]
    nts = [A for A in g.nonterminals if A != g.start]
    head = ["State"] + terms + nts
    rows = ["| " + " | ".join(head) + " |", "|---" * len(head) + "|"]
    for i in range(t.n_states):
        cells = [str(i)]
        for a in terms:
            acts = t.action.get((i, a), [])
            cells.append(" / ".join(LRTable.fmt(x) for x in acts))
        for A in nts:
            j = t.goto.get((i, A))
            cells.append("" if j is None else str(j))
        rows.append("| " + " | ".join(cells) + " |")
    return "\n".join(rows)


def conflicts_md(t) -> str:
    if isinstance(t, LL1Table):
        if t.is_ll1:
            return "No conflicts: the grammar is LL(1)."
        return "\n".join(f"- M[{A}, {a}] = " + " ; ".join(t.grammar.production_str(p) for p in ps)
                         for (A, a), ps in t.conflicts.items())
    if t.is_conflict_free:
        return f"No conflicts: the grammar is {t.method}."
    return "\n".join(f"- state {c['state']}, on '{c['symbol']}': {c['type']} "
                     f"({' / '.join(LRTable.fmt(x) for x in c['actions'])})" for c in t.conflicts)


def trace_md(trace, lr: bool = False) -> str:
    head = ["Stack", "Symbols", "Input", "Action"] if lr else ["Stack", "Input", "Action"]
    rows = ["| " + " | ".join(head) + " |", "|---" * len(head) + "|"]
    rows += ["| " + " | ".join(r) + " |" for r in trace]
    return "\n".join(rows)
