"""Nullable, FIRST and FOLLOW sets (Aho, Lam, Sethi, Ullman §4.4.2)."""
from __future__ import annotations

from .grammar import EPS, END, Grammar


def nullable(g: Grammar) -> set[str]:
    N: set[str] = set()
    changed = True
    while changed:
        changed = False
        for A, rhs in g.productions:
            if A not in N and all(s in N for s in rhs):
                N.add(A)
                changed = True
    return N


def first_sets(g: Grammar) -> dict[str, set[str]]:
    """FIRST(A) for every nonterminal A; contains EPS iff A is nullable."""
    F = {A: set() for A in g.nonterminals}
    changed = True
    while changed:
        changed = False
        for A, rhs in g.productions:
            new = first_of_seq(g, rhs, F)
            if not new <= F[A]:
                F[A] |= new
                changed = True
    return F


def first_of_seq(g: Grammar, seq, F: dict[str, set[str]]) -> set[str]:
    """FIRST of a symbol string; contains EPS iff the whole string is nullable."""
    out: set[str] = set()
    for s in seq:
        if not g.is_nonterminal(s):
            out.add(s)
            return out
        out |= F[s] - {EPS}
        if EPS not in F[s]:
            return out
    out.add(EPS)
    return out


def follow_sets(g: Grammar, F: dict[str, set[str]] | None = None) -> dict[str, set[str]]:
    F = F or first_sets(g)
    W = {A: set() for A in g.nonterminals}
    W[g.start].add(END)
    changed = True
    while changed:
        changed = False
        for A, rhs in g.productions:
            for i, B in enumerate(rhs):
                if not g.is_nonterminal(B):
                    continue
                beta = first_of_seq(g, rhs[i + 1:], F)
                new = (beta - {EPS}) | (W[A] if EPS in beta else set())
                if not new <= W[B]:
                    W[B] |= new
                    changed = True
    return W
