"""Reference answers come from (a) ALSU 'Dragon Book' 2e worked examples,
(b) the KITS CSE Unit II handwritten notes (Q1–Q7 on FIRST/FOLLOW), and
(c) IIT Kharagpur CS31003 Class Test 1, Autumn 2026, Q1."""
from cdbench import *
from cdbench.grammar import EPS as e

G = Grammar.parse

EXPR_LR = """
E -> E + T | T
T -> T * F | F
F -> ( E ) | id
"""
EXPR_LL = """
E -> T E'
E' -> + T E' | ε
T -> F T'
T' -> * F T' | ε
F -> ( E ) | id
"""


def FF(g):
    F = first_sets(g)
    return F, follow_sets(g, F)

# ------------------------------------------------------ FIRST / FOLLOW (notes)


def test_notes_q1_expression_grammar():
    F, W = FF(G(EXPR_LL))
    assert F["E"] == F["T"] == F["F"] == {"(", "id"}
    assert F["E'"] == {"+", e} and F["T'"] == {"*", e}
    assert W["E"] == W["E'"] == {")", "$"}
    assert W["T"] == W["T'"] == {"+", ")", "$"}
    assert W["F"] == {"*", "+", ")", "$"}


def test_notes_q2():
    F, W = FF(G("S -> a A B | b A | ε\nA -> a A b | ε\nB -> b B | ε"))
    assert F == {"S": {"a", "b", e}, "A": {"a", e}, "B": {"b", e}}
    assert W == {"S": {"$"}, "A": {"b", "$"}, "B": {"$"}}


def test_notes_q3_left_recursion_then_sets():
    g = eliminate_left_recursion(G("S -> ( L ) | a\nL -> L , S | S"))
    assert g == G("S -> ( L ) | a\nL -> S L'\nL' -> , S L' | ε")
    F, W = FF(g)
    assert F["S"] == F["L"] == {"(", "a"} and F["L'"] == {",", e}
    assert W["S"] == {",", ")", "$"} and W["L"] == W["L'"] == {")"}


def test_notes_q4_is_lr1_not_lalr1():
    g = G("S -> A a | b A c | B c | b B a\nA -> d\nB -> d")
    F, W = FF(g)
    assert F == {"S": {"b", "d"}, "A": {"d"}, "B": {"d"}}
    assert W == {"S": {"$"}, "A": {"a", "c"}, "B": {"a", "c"}}
    assert clr_table(g).is_conflict_free
    c = lalr_table(g).conflicts
    assert c and all(x["type"] == "reduce/reduce" for x in c)


def test_notes_q5_is_ll1_not_slr():
    g = G("S -> A a A b | B b B a\nA -> ε\nB -> ε")
    F, W = FF(g)
    assert F == {"S": {"a", "b"}, "A": {e}, "B": {e}}
    assert W == {"S": {"$"}, "A": {"a", "b"}, "B": {"a", "b"}}
    assert ll1_table(g).is_ll1
    assert not slr_table(g).is_conflict_free
    assert lalr_table(g).is_conflict_free


def test_notes_q6():
    g = eliminate_left_recursion(G("S -> a | ^ | ( T )\nT -> T , S | S"))
    F, W = FF(g)
    assert F["S"] == F["T"] == {"a", "^", "("} and F["T'"] == {",", e}
    assert W["S"] == {",", ")", "$"} and W["T"] == W["T'"] == {")"}


def test_notes_q7_dangling_else():
    g = left_factor(G("S -> i E t S | i E t S e S | a\nE -> b"))
    assert g == G("S -> i E t S S' | a\nS' -> e S | ε\nE -> b")
    F, W = FF(g)
    assert F == {"S": {"i", "a"}, "S'": {"e", e}, "E": {"b"}}
    assert W == {"S": {"e", "$"}, "S'": {"e", "$"}, "E": {"t"}}
    t = ll1_table(g)
    assert list(t.conflicts) == [("S'", "e")]

# ---------------------------------------------------------------- LL(1)


def test_iitkgp_ct1_q1_conflicts():
    g = G("S -> U V\nU -> a U | b U | ε\nV -> a V a | b V b | c W\nW -> c W | ε")
    F, W = FF(g)
    assert W == {"S": {"$"}, "U": {"a", "b", "c"}, "V": {"a", "b", "$"}, "W": {"a", "b", "$"}}
    assert sorted(ll1_table(g).conflicts) == [("U", "a"), ("U", "b")]


def test_ll1_parse_expression():
    t = ll1_table(G(EXPR_LL))
    assert t.is_ll1
    ok, trace = ll1_parse(t, "id + id * id".split())
    assert ok and trace[-1][2] == "accept"
    assert not ll1_parse(t, "id + * id".split())[0]


def test_left_recursion_expression():
    assert eliminate_left_recursion(G(EXPR_LR)) == G(EXPR_LL)
    assert has_left_recursion(G(EXPR_LR)) and not has_left_recursion(G(EXPR_LL))


def test_indirect_left_recursion_alsu_4_20():
    g = eliminate_left_recursion(G("S -> A a | b\nA -> A c | S d | ε"))
    assert g == G("S -> A a | b\nA -> b d A' | A'\nA' -> c A' | a d A' | ε")

# ---------------------------------------------------------------- LR family


def test_expression_grammar_lr():
    g = G(EXPR_LR)
    assert len(lr0_automaton(g).states) == 12
    assert not lr0_table(g).is_conflict_free
    s = slr_table(g)
    assert s.is_conflict_free
    # ALSU Fig 4.37 (productions 1..6 = E+T, T, T*F, F, (E), id)
    assert s.action[(0, "id")] == [("s", 5)]
    assert s.action[(2, "+")] == [("r", 2)] and s.action[(2, "*")] == [("s", 7)]
    assert s.action[(1, "$")] == [("acc",)]
    assert s.goto[(0, "E")] == 1 and s.goto[(4, "E")] == 8
    assert len(lr1_automaton(g).states) == 22
    assert len(lalr_automaton(g).states) == 12
    ok, _ = lr_parse(s, "id * id + id".split())
    assert ok


def test_alsu_4_54_cc_grammar():
    g = G("S -> C C\nC -> c C | d")
    assert len(lr1_automaton(g).states) == 10
    assert len(lalr_automaton(g).states) == 7
    c = clr_table(g)
    assert c.action[(0, "c")] == [("s", 3)] and c.action[(0, "d")] == [("s", 4)]
    assert c.action[(4, "c")] == [("r", 3)] and c.action[(7, "$")] == [("r", 3)]
    assert (4, "$") not in c.action
    assert lalr_table(g).is_conflict_free
    assert lr_parse(lalr_table(g), "c d d".split())[0]


def test_alsu_4_49_lvalue_grammar_slr_conflict():
    g = G("S -> L = R | R\nL -> * R | id\nR -> L")
    conf = slr_table(g).conflicts
    assert len(conf) == 1 and conf[0]["state"] == 2 and conf[0]["symbol"] == "="
    assert conf[0]["type"] == "shift/reduce"
    assert lalr_table(g).is_conflict_free


def test_ambiguous_grammar_is_not_lr():
    g = G("E -> E + E | E * E | id")
    assert not clr_table(g).is_conflict_free

# ---------------------------------------------------------------- automata


def test_alsu_abb():
    nfa = thompson("(a|b)*abb")
    assert nfa.n_states == 11                     # ALSU Fig 3.34
    dfa = subset_construction(nfa)
    assert dfa.n_states == 5                      # ALSU Fig 3.36 (A..E)
    m = minimize(dfa)
    assert m.n_states == 4
    for w, ok in [("abb", True), ("aabb", True), ("babb", True), ("ab", False), ("abba", False), ("", False)]:
        assert m.accepts(w) is ok
    hand = DFA(["a", "b"], 4, 0, {3},
               {(0, "a"): 1, (0, "b"): 0, (1, "a"): 1, (1, "b"): 2,
                (2, "a"): 1, (2, "b"): 3, (3, "a"): 1, (3, "b"): 0})
    assert equivalent(m, hand) == (True, None)
    wrong = DFA(["a", "b"], 4, 0, {3}, dict(hand.trans, **{}))
    wrong.trans[(3, "b")] = 3
    eq, cex = equivalent(m, wrong)
    assert not eq and cex == "abbb"


def test_regex_misc():
    assert minimize(subset_construction(thompson("a*"))).n_states == 1
    assert regex_to_min_dfa("(a|b)*").n_states == 1
    assert regex_to_min_dfa("a(b|c)*").n_states == 2
    assert equivalent(regex_to_min_dfa("(a*b*)*"), regex_to_min_dfa("(a|b)*"))[0]
    assert regex_to_min_dfa("ab+").accepts("abbb") and not regex_to_min_dfa("ab+").accepts("a")
    assert regex_to_min_dfa("ab?").accepts("a")

# ---------------------------------------------------------------- generator


def test_generator_deterministic_and_reduced():
    for tier in TIERS:
        g1 = generate_grammar(7, tier)
        assert g1 == generate_grammar(7, tier)
        assert g1.is_reduced() and not g1.has_cycle()


def test_generator_targets():
    for target in ["ll1", "not_ll1", "slr_not_ll1", "lalr_not_slr"]:
        g = generate_grammar(1, "medium", target)
        assert g is not None, target
        assert TARGETS[target](classify(g))


def test_isomorphic_rename_preserves_structure():
    g = G(EXPR_LR)
    h = rename_isomorphic(g, seed=3)
    assert set(h.terminals).isdisjoint(g.terminals)
    assert classify(h) == classify(g)
    assert len(lr1_automaton(h).states) == 22


def test_strict_algorithm_419_expands_everything():
    g = eliminate_left_recursion(G("S -> ( L ) | a\nL -> L , S | S"), strict=True)
    assert g == G("S -> ( L ) | a\nL -> ( L ) L' | a L'\nL' -> , S L' | ε")
