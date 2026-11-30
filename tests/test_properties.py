"""Randomised cross-validation of every solver against an independent oracle."""
import re
from itertools import product

import pytest

from cdbench import *
from cdbench.earley import earley_recognize, bounded_equivalent
from cdbench.generator import TIERS

SEEDS = range(60)
MAXLEN = {"easy": 6, "medium": 5, "hard": 4, "expert": 4}


def strings(g, L):
    for n in range(L + 1):
        yield from product(g.terminals, repeat=n)


@pytest.mark.parametrize("tier", ["easy", "medium", "hard"])
def test_parsers_agree_with_earley(tier):
    """Whenever a table is conflict-free, its parser must accept exactly L(G)."""
    checked = 0
    for seed in SEEDS:
        g = generate_grammar(seed, tier)
        tabs = {"LL1": ll1_table(g), "SLR": slr_table(g), "LALR": lalr_table(g), "CLR": clr_table(g)}
        for w in strings(g, MAXLEN[tier]):
            truth = earley_recognize(g, w)
            if tabs["LL1"].is_ll1:
                assert ll1_parse(tabs["LL1"], list(w))[0] == truth, (seed, "LL1", w)
            for k in ("SLR", "LALR", "CLR"):
                if tabs[k].is_conflict_free:
                    assert lr_parse(tabs[k], list(w))[0] == truth, (seed, k, w)
            checked += 1
    assert checked > 1000


@pytest.mark.parametrize("tier", list(TIERS))
def test_class_hierarchy(tier):
    for seed in SEEDS:
        g = generate_grammar(seed, tier)
        c = classify(g)
        assert c["LR0"] <= c["SLR"] <= c["LALR"] <= c["CLR"], seed
        assert c["LL1"] <= c["CLR"], seed                     # every LL(1) grammar is LR(1)
        assert len(lalr_automaton(g).states) == len(lr0_automaton(g).states)


@pytest.mark.parametrize("tier", ["easy", "medium"])
def test_transforms_preserve_language(tier):
    for seed in SEEDS:
        g = generate_grammar(seed, tier)
        lf = left_factor(g)
        assert not needs_left_factoring(lf)
        assert bounded_equivalent(g, lf, MAXLEN[tier])[0], seed
        if any(not r for _, r in g.productions):
            continue                                          # Alg 4.19 precondition
        lr = eliminate_left_recursion(g)
        assert not has_left_recursion(lr), seed
        assert bounded_equivalent(g, lr, MAXLEN[tier])[0], seed


def test_regex_pipeline_against_python_re():
    for seed in range(150):
        for tier in ("easy", "medium", "hard"):
            rx = generate_regex(seed, tier)
            nfa = thompson(rx)
            d = subset_construction(nfa)
            m = minimize(d)
            assert m.n_states <= d.n_states
            assert minimize(m).n_states == m.n_states            # idempotent
            assert equivalent(d, m)[0]
            sigma = sorted(set(c for c in rx if c.isalpha()))
            for n in range(6):
                for w in product(sigma, repeat=n):
                    s = "".join(w)
                    assert m.accepts(s) == bool(re.fullmatch(rx, s)), (rx, s)


def test_target_classes_reachable():
    """Every benchmark class can be sampled at medium/hard difficulty."""
    for tier in ("medium", "hard"):
        for target in ("ll1", "not_ll1", "slr_not_ll1", "lalr_not_slr", "clr_not_lalr", "not_clr"):
            assert generate_grammar(3, tier, target) is not None, (tier, target)
