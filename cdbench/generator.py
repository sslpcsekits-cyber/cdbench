"""Difficulty-controlled random grammars and regexes, plus isomorphic renaming.

Every generated grammar is *reduced* (all nonterminals reachable and
productive) and *cycle-free*. Difficulty tiers control size and the share of
ε-productions; `target` uses rejection sampling to hit a parser class, so the
benchmark can balance e.g. LL(1) vs not-LL(1) or SLR-but-not-LL(1).
"""
from __future__ import annotations

import random
from dataclasses import dataclass

from .grammar import Grammar
from .ll1 import ll1_table
from .lr import classify

TIERS = {
    #        nts  terms  max_alts  max_len  p_eps  p_nt
    "easy":   (2,   3,     2,        3,     0.15, 0.35),
    "medium": (3,   4,     3,        4,     0.25, 0.45),
    "hard":   (4,   5,     3,        4,     0.30, 0.50),
    "expert": (5,   6,     4,        5,     0.30, 0.55),
}

NT_NAMES = ["S", "A", "B", "C", "D", "E", "F", "G"]
T_NAMES = ["a", "b", "c", "d", "e", "f", "g", "h"]

TARGETS = {
    "any": lambda c: True,
    "ll1": lambda c: c["LL1"],
    "not_ll1": lambda c: not c["LL1"],
    "slr_not_ll1": lambda c: c["SLR"] and not c["LL1"],
    "lalr_not_slr": lambda c: c["LALR"] and not c["SLR"],
    "clr_not_lalr": lambda c: c["CLR"] and not c["LALR"],
    "not_clr": lambda c: not c["CLR"],
}


def _random_grammar(rng: random.Random, tier: str) -> Grammar:
    n_nt, n_t, max_alts, max_len, p_eps, p_nt = TIERS[tier]
    nts, ts = NT_NAMES[:n_nt], T_NAMES[:n_t]
    prods = []
    for A in nts:
        k = rng.randint(1, max_alts)
        alts = set()
        for _ in range(k):
            if rng.random() < p_eps:
                alts.add(())
                continue
            L = rng.randint(1, max_len)
            alts.add(tuple(rng.choice(nts) if rng.random() < p_nt else rng.choice(ts) for _ in range(L)))
        for alt in sorted(alts, key=lambda x: (len(x), x)):
            prods.append((A, alt))
    return Grammar("S", prods)


def _acceptable(g: Grammar, n_nt: int, min_terms: int) -> bool:
    return (len(g.nonterminals) == n_nt and g.is_reduced() and not g.has_cycle()
            and len(g.terminals) >= min_terms)


def _plant_lr1_not_lalr(rng: random.Random, tier: str) -> Grammar | None:
    """Embed the canonical LR(1)-but-not-LALR(1) gadget
         X -> P x | y P z | Q z | y Q x ;  P -> w ;  Q -> w
    into a random conflict-free host grammar, with symbols drawn from the host.
    The result is re-classified, so a returned grammar is guaranteed CLR ∧ ¬LALR."""
    n_nt, n_t = TIERS[tier][0], TIERS[tier][1]
    host_nt = max(1, n_nt - 2)
    for _ in range(2000):
        host = _random_grammar(rng, tier)
        kept = [(A, r) for A, r in host.productions if A in NT_NAMES[:host_nt]
                and all(s not in NT_NAMES[host_nt:] for s in r)]
        if not any(A == "S" for A, _ in kept):
            continue
        host = Grammar("S", kept)
        if not host.is_reduced() or host.has_cycle():
            continue
        P, Q = NT_NAMES[host_nt], NT_NAMES[host_nt + 1] if host_nt + 1 < len(NT_NAMES) else "H"
        x, y, z, w = rng.sample(T_NAMES[:max(n_t, 4)], 4)
        hook = rng.choice([alt for alt in host.alternatives("S")])
        k = rng.randint(0, len(hook))
        # S gets a new alternative that routes into the gadget, keeping a host prefix
        gadget_entry = hook[:k] + ("X",)
        prods = list(host.productions) + [
            ("S", gadget_entry),
            ("X", (P, x)), ("X", (y, P, z)), ("X", (Q, z)), ("X", (y, Q, x)),
            (P, (w,)), (Q, (w,)),
        ]
        g = Grammar("S", prods)
        if not g.is_reduced() or g.has_cycle():
            continue
        c = classify(g)
        if c["CLR"] and not c["LALR"]:
            names = {"X": NT_NAMES[min(host_nt + 2, len(NT_NAMES) - 1)]}
            if names["X"] in g.nonterminals:
                return g                        # keep the name X if the letter is taken
            return Grammar(g.start, [(names.get(A, A), tuple(names.get(s, s) for s in r))
                                     for A, r in g.productions])
    return None


def generate_grammar(seed: int, tier: str = "medium", target: str = "any",
                     max_tries: int = 20_000) -> Grammar | None:
    """Deterministic in `seed`. Returns None if the target class was not hit."""
    rng = random.Random(f"{seed}-{tier}-{target}")
    n_nt, n_t = TIERS[tier][0], TIERS[tier][1]
    want = TARGETS[target]
    if target == "clr_not_lalr":
        return _plant_lr1_not_lalr(rng, tier)
    for _ in range(max_tries):
        g = _random_grammar(rng, tier)
        if not _acceptable(g, n_nt, max(2, n_t - 1)):
            continue
        if target == "any" or want(classify(g)):
            return g
    return None


def rename_isomorphic(g: Grammar, seed: int, style: str = "words") -> Grammar:
    """Consistently rename all symbols (contamination control for RQ4).

    style="words": nonterminals become e.g. Qx, Vz; terminals become short
    lowercase words, so a textbook grammar like E -> E + T | T no longer looks
    like anything in the training data, while its structure is unchanged.
    """
    rng = random.Random(seed)
    nt_pool = [f"{a}{b}" for a in "QRVWXYZKMN" for b in "xyzwk"]
    t_pool = ["lo", "ka", "mu", "zi", "pe", "ro", "ta", "vu", "ne", "ji", "ho", "wa", "bi", "se"]
    rng.shuffle(nt_pool)
    rng.shuffle(t_pool)
    ren = {}
    for i, A in enumerate(g.nonterminals):
        ren[A] = nt_pool[i]
    for i, a in enumerate(g.terminals):
        ren[a] = t_pool[i]
    return Grammar(ren[g.start], [(ren[A], tuple(ren[s] for s in rhs)) for A, rhs in g.productions])


# ------------------------------------------------------------------- regexes

REGEX_TIERS = {
    #          alphabet  depth
    "easy":   ("ab", 2),
    "medium": ("ab", 3),
    "hard":   ("abc", 4),
}


def generate_regex(seed: int, tier: str = "medium") -> str:
    rng = random.Random(f"re-{seed}-{tier}")
    sigma, depth = REGEX_TIERS[tier]

    def gen(d):
        if d == 0 or rng.random() < 0.25:
            return rng.choice(sigma)
        op = rng.choices(["cat", "alt", "star", "plus", "opt"], [4, 3, 2, 1, 1])[0]
        if op == "cat":
            return gen(d - 1) + gen(d - 1)
        if op == "alt":
            return f"({gen(d - 1)}|{gen(d - 1)})"
        x = gen(d - 1)
        if len(x) > 1 and not (x.startswith("(") and x.endswith(")")):
            x = f"({x})"
        return x + {"star": "*", "plus": "+", "opt": "?"}[op]

    while True:
        r = gen(depth)
        if len(r) >= 3 and any(op in r for op in "*+|"):
            return r


@dataclass
class GrammarStats:
    n_nonterminals: int
    n_terminals: int
    n_productions: int
    n_eps: int
    max_rhs: int
    lr0_states: int
    lr1_states: int


def stats(g: Grammar) -> GrammarStats:
    from .lr import lr0_automaton, lr1_automaton
    return GrammarStats(
        len(g.nonterminals), len(g.terminals), len(g.productions),
        sum(1 for _, r in g.productions if not r),
        max(len(r) for _, r in g.productions),
        len(lr0_automaton(g).states), len(lr1_automaton(g).states),
    )
