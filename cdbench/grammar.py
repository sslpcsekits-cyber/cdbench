"""Context-free grammar representation.

Grammar text format (one nonterminal per line, symbols separated by spaces):

    E  -> T E'
    E' -> + T E' | ε
    T  -> F T'
    T' -> * F T' | ε
    F  -> ( E ) | id

* The left-hand side of the first line is the start symbol.
* Every symbol that appears on a left-hand side is a nonterminal; all other
  symbols are terminals.
* The empty string can be written as ε, eps, epsilon or #.
"""
from __future__ import annotations

EPS = "ε"
END = "$"
_EPS_SPELLINGS = {"ε", "eps", "epsilon", "#", "€"}


class Grammar:
    def __init__(self, start: str, productions):
        self.start = start
        self.productions: list[tuple[str, tuple[str, ...]]] = []
        for lhs, rhs in productions:
            rhs = tuple(s for s in rhs if s not in _EPS_SPELLINGS)
            p = (lhs, rhs)
            if p not in self.productions:
                self.productions.append(p)
        self.nonterminals: list[str] = []
        for lhs, _ in self.productions:
            if lhs not in self.nonterminals:
                self.nonterminals.append(lhs)
        if start not in self.nonterminals:
            raise ValueError(f"start symbol {start!r} has no productions")
        nts = set(self.nonterminals)
        self.terminals: list[str] = []
        for _, rhs in self.productions:
            for s in rhs:
                if s not in nts and s not in self.terminals:
                    self.terminals.append(s)
        if END in self.terminals:
            raise ValueError("'$' is reserved for end-of-input")

    # ------------------------------------------------------------------ parsing
    @classmethod
    def parse(cls, text: str) -> "Grammar":
        prods, start = [], None
        for raw in text.strip().splitlines():
            line = raw.strip()
            if not line or line.startswith("%"):
                continue
            for arrow in ("->", "→", "::="):
                if arrow in line:
                    lhs, rhs = line.split(arrow, 1)
                    break
            else:
                raise ValueError(f"no '->' in line: {raw!r}")
            lhs = lhs.strip()
            if start is None:
                start = lhs
            for alt in rhs.split("|"):
                prods.append((lhs, tuple(alt.split())))
        if start is None:
            raise ValueError("empty grammar")
        return cls(start, prods)

    # ---------------------------------------------------------------- utilities
    def is_nonterminal(self, s: str) -> bool:
        return s in self.nonterminals

    def alternatives(self, A: str) -> list[tuple[str, ...]]:
        return [rhs for lhs, rhs in self.productions if lhs == A]

    def fresh_name(self, base: str) -> str:
        name = base + "'"
        used = set(self.nonterminals) | set(self.terminals)
        while name in used:
            name += "'"
        return name

    def augmented(self) -> "Grammar":
        """Return G' with new start S' -> S as production 0."""
        s2 = self.fresh_name(self.start)
        return Grammar(s2, [(s2, (self.start,))] + self.productions)

    def production_str(self, i: int) -> str:
        lhs, rhs = self.productions[i]
        return f"{lhs} -> {' '.join(rhs) if rhs else EPS}"

    def __str__(self) -> str:
        lines = []
        for A in self.nonterminals:
            alts = [" ".join(r) if r else EPS for r in self.alternatives(A)]
            lines.append(f"{A} -> {' | '.join(alts)}")
        return "\n".join(lines)

    def __repr__(self) -> str:
        return f"Grammar({self.start!r}, {len(self.productions)} productions)"

    def __eq__(self, other) -> bool:
        return (isinstance(other, Grammar) and self.start == other.start
                and set(self.productions) == set(other.productions))

    def __hash__(self):
        return hash((self.start, frozenset(self.productions)))

    # ----------------------------------------------------------- sanity checks
    def productive(self) -> set[str]:
        prod: set[str] = set()
        changed = True
        while changed:
            changed = False
            for A, rhs in self.productions:
                if A not in prod and all(s in prod or not self.is_nonterminal(s) for s in rhs):
                    prod.add(A)
                    changed = True
        return prod

    def reachable(self) -> set[str]:
        seen, stack = {self.start}, [self.start]
        while stack:
            A = stack.pop()
            for rhs in self.alternatives(A):
                for s in rhs:
                    if self.is_nonterminal(s) and s not in seen:
                        seen.add(s)
                        stack.append(s)
        return seen

    def is_reduced(self) -> bool:
        """True if every nonterminal is reachable and productive."""
        nts = set(self.nonterminals)
        return self.productive() == nts and self.reachable() == nts

    def has_cycle(self) -> bool:
        """True if A =>+ A for some A (unit/nullable chains)."""
        from .analysis import nullable
        N = nullable(self)
        edges = {A: set() for A in self.nonterminals}
        for A, rhs in self.productions:
            for i, s in enumerate(rhs):
                if self.is_nonterminal(s) and all(x in N for x in rhs[:i]) and all(x in N for x in rhs[i + 1:]):
                    edges[A].add(s)
        for A in self.nonterminals:
            seen, stack = set(), list(edges[A])
            while stack:
                B = stack.pop()
                if B == A:
                    return True
                if B not in seen:
                    seen.add(B)
                    stack.extend(edges[B])
        return False
