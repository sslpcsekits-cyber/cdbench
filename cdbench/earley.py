"""General CFG membership (Earley) and bounded language comparison.

Used as an independent oracle: (1) to cross-check the LL/LR parsers, and
(2) to grade grammar transformations (left recursion, left factoring,
LLM-produced grammars) by bounded language equivalence.
"""
from __future__ import annotations

from itertools import product

from .analysis import nullable
from .grammar import Grammar


def earley_recognize(g: Grammar, tokens) -> bool:
    N = nullable(g)
    n = len(tokens)
    chart = [set() for _ in range(n + 1)]
    S0 = "\x00START"
    prods = g.productions + [(S0, (g.start,))]
    by_lhs: dict[str, list[int]] = {}
    for i, (A, _) in enumerate(prods):
        by_lhs.setdefault(A, []).append(i)
    start_item = (len(prods) - 1, 0, 0)
    chart[0].add(start_item)
    for k in range(n + 1):
        agenda = list(chart[k])
        while agenda:
            p, d, o = agenda.pop()
            A, rhs = prods[p]
            if d < len(rhs):
                X = rhs[d]
                if X in by_lhs:                                   # predict
                    for q in by_lhs[X]:
                        it = (q, 0, k)
                        if it not in chart[k]:
                            chart[k].add(it); agenda.append(it)
                    if X in N:                                    # Aycock–Horspool fix
                        it = (p, d + 1, o)
                        if it not in chart[k]:
                            chart[k].add(it); agenda.append(it)
                elif k < n and tokens[k] == X:                    # scan
                    chart[k + 1].add((p, d + 1, o))
            else:                                                 # complete
                for (p2, d2, o2) in list(chart[o]):
                    r2 = prods[p2][1]
                    if d2 < len(r2) and r2[d2] == A:
                        it = (p2, d2 + 1, o2)
                        if it not in chart[k]:
                            chart[k].add(it); agenda.append(it)
    return (start_item[0], 1, 0) in chart[n]


def language_upto(g: Grammar, max_len: int, alphabet=None) -> set[tuple[str, ...]]:
    sigma = sorted(alphabet or g.terminals)
    out = set()
    for L in range(max_len + 1):
        for w in product(sigma, repeat=L):
            if earley_recognize(g, w):
                out.add(w)
    return out


def bounded_equivalent(g1: Grammar, g2: Grammar, max_len: int = 6):
    """Compare L(g1) and L(g2) on all strings up to max_len.
    Returns (equal, shortest counterexample or None)."""
    sigma = sorted(set(g1.terminals) | set(g2.terminals))
    for L in range(max_len + 1):
        for w in product(sigma, repeat=L):
            if earley_recognize(g1, w) != earley_recognize(g2, w):
                return False, w
    return True, None
