"""Grammar transformations: left-recursion elimination and left factoring.

Both follow ALSU §4.3 (Algorithm 4.19 and Algorithm 4.21) and name new
nonterminals A', A'', ... exactly as the textbook and most lecture notes do.
"""
from __future__ import annotations

from .grammar import Grammar


def _dedupe(seq):
    return list(dict.fromkeys(seq))


class _Builder:
    def __init__(self, g: Grammar):
        self.start = g.start
        self.order = list(g.nonterminals)
        self.prods = {A: list(g.alternatives(A)) for A in self.order}
        self.used = set(g.nonterminals) | set(g.terminals)

    def fresh(self, A: str) -> str:
        name = A + "'"
        while name in self.used:
            name += "'"
        self.used.add(name)
        return name

    def insert_after(self, A: str, B: str):
        self.order.insert(self.order.index(A) + 1, B)

    def grammar(self) -> Grammar:
        return Grammar(self.start, [(A, r) for A in self.order for r in self.prods[A]])


def _immediate(b: _Builder, A: str) -> bool:
    alts = b.prods[A]
    rec = [alt[1:] for alt in alts if alt and alt[0] == A and len(alt) > 1]
    non = [alt for alt in alts if not (alt and alt[0] == A)]
    if not rec:
        # drop useless A -> A if present
        b.prods[A] = non
        return False
    A2 = b.fresh(A)
    b.insert_after(A, A2)
    b.prods[A] = [beta + (A2,) for beta in non]
    b.prods[A2] = [alpha + (A2,) for alpha in rec] + [()]
    return True


def eliminate_immediate_left_recursion(g: Grammar) -> Grammar:
    b = _Builder(g)
    for A in list(b.order):
        _immediate(b, A)
    return b.grammar()


def _left_derives(b: _Builder, src: str, dst: str) -> bool:
    """src =>+ dst ... using leading symbols of the current productions."""
    seen, stack = set(), [src]
    while stack:
        A = stack.pop()
        for alt in b.prods.get(A, ()):
            if alt and alt[0] in b.prods:
                if alt[0] == dst:
                    return True
                if alt[0] not in seen:
                    seen.add(alt[0])
                    stack.append(alt[0])
    return False


def eliminate_left_recursion(g: Grammar, strict: bool = False) -> Grammar:
    """ALSU Algorithm 4.19 (assumes no cycles / ε-productions, as the textbook does).

    strict=True  : the algorithm verbatim – every Ai -> Aj γ (j < i) is expanded.
    strict=False : (default) expand Ai -> Aj γ only when Aj left-derives Ai, i.e.
                   only where an indirect cycle really exists. This reproduces the
                   answers found in lecture notes, which leave e.g. L -> S alone.
    """
    b = _Builder(g)
    original = list(b.order)
    for i, Ai in enumerate(original):
        changed = True
        while changed:
            changed = False
            for Aj in original[:i]:
                if not any(alt and alt[0] == Aj for alt in b.prods[Ai]):
                    continue
                if not strict and not _left_derives(b, Aj, Ai):
                    continue
                new = []
                for alt in b.prods[Ai]:
                    if alt and alt[0] == Aj:
                        new.extend(d + alt[1:] for d in b.prods[Aj])
                    else:
                        new.append(alt)
                b.prods[Ai] = _dedupe(new)
                changed = True
            if strict:
                break
        _immediate(b, Ai)
    return b.grammar()


def has_left_recursion(g: Grammar) -> bool:
    """True if A =>+ A α for some A (direct or indirect, through nullable prefixes)."""
    from .analysis import nullable
    N = nullable(g)
    edges = {A: set() for A in g.nonterminals}
    for A, rhs in g.productions:
        for s in rhs:
            if g.is_nonterminal(s):
                edges[A].add(s)
            if s not in N:
                break
    for A in g.nonterminals:
        seen, stack = set(), list(edges[A])
        while stack:
            B = stack.pop()
            if B == A:
                return True
            if B not in seen:
                seen.add(B)
                stack.extend(edges[B])
    return False


def _lcp(seqs):
    out = []
    for col in zip(*seqs):
        if all(c == col[0] for c in col):
            out.append(col[0])
        else:
            break
    return tuple(out)


def left_factor(g: Grammar) -> Grammar:
    """ALSU Algorithm 4.21: repeatedly factor the common prefix of alternatives."""
    b = _Builder(g)
    changed = True
    while changed:
        changed = False
        for A in list(b.order):
            alts = b.prods[A]
            groups: dict[str, list] = {}
            for alt in alts:
                if alt:
                    groups.setdefault(alt[0], []).append(alt)
            for first, grp in groups.items():
                if len(grp) < 2:
                    continue
                prefix = _lcp(grp)
                A2 = b.fresh(A)
                b.insert_after(A, A2)
                new_alts, placed = [], False
                for alt in alts:
                    if alt in grp:
                        if not placed:
                            new_alts.append(prefix + (A2,))
                            placed = True
                    else:
                        new_alts.append(alt)
                b.prods[A] = new_alts
                b.prods[A2] = _dedupe(alt[len(prefix):] for alt in grp)
                changed = True
                break
            if changed:
                break
    return b.grammar()


def needs_left_factoring(g: Grammar) -> bool:
    for A in g.nonterminals:
        firsts = [alt[0] for alt in g.alternatives(A) if alt]
        if len(firsts) != len(set(firsts)):
            return True
    return False
