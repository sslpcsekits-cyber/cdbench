"""CD-Bench: verified reference solvers for compiler-design construction tasks."""
from .grammar import EPS, END, Grammar
from .analysis import nullable, first_sets, follow_sets, first_of_seq
from .ll1 import ll1_table, ll1_parse, LL1Table
from .lr import (lr0_automaton, lr1_automaton, lalr_automaton,
                 lr0_table, slr_table, clr_table, lalr_table, lr_parse, classify, LRTable)
from .transform import (eliminate_left_recursion, eliminate_immediate_left_recursion,
                        left_factor, has_left_recursion, needs_left_factoring)
from .automata import parse_regex, thompson, subset_construction, minimize, regex_to_min_dfa, equivalent, NFA, DFA
from .generator import generate_grammar, generate_regex, rename_isomorphic, stats, TIERS, TARGETS

__version__ = "0.1.0"
