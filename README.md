# CD-Bench — verified reference solvers for compiler-design construction tasks

Core library for the CD-Bench study (*Can LLMs carry out the compiler-construction
algorithms of the undergraduate syllabus?*). Every task in the benchmark is
generated and graded by these solvers, so no answer is hand-marked.

Pure Python 3.10+, no dependencies (pytest only for tests). Runs on free Colab.

## What is covered (JNTUK R23 23CS6T03, Units I–II)

| Module | Algorithms | ALSU reference |
|---|---|---|
| `automata` | regex → NFA (Thompson), subset construction, DFA minimization, DFA equivalence with shortest counterexample | Alg. 3.20, 3.23, 3.39 |
| `transform` | left-recursion elimination (immediate + indirect), left factoring | Alg. 4.19, 4.21 |
| `analysis` | nullable, FIRST, FOLLOW | §4.4.2 |
| `ll1` | LL(1) table, conflict cells, table-driven parse trace | Alg. 4.31, 4.34 |
| `lr` | LR(0)/LR(1)/LALR item sets and GOTO, LR(0)/SLR/CLR/LALR tables, conflict typing, shift-reduce trace, `classify()` | §4.6–4.7 |
| `earley` | general CFG membership, bounded language equivalence (grades transformed or LLM-written grammars) | — |
| `generator` | difficulty-tiered random grammars & regexes, sampling to a target class, isomorphic renaming | — |
| `render` | textbook-style Markdown: FIRST/FOLLOW table, M[A,a], item sets, ACTION/GOTO, traces | — |

## Quick start

```python
from cdbench import *
from cdbench.render import first_follow_md, lr_md, conflicts_md

g = Grammar.parse("""
S -> L = R | R
L -> * R | id
R -> L
""")
print(first_follow_md(g))
print(conflicts_md(slr_table(g)))     # state 2, on '=': shift/reduce
print(lr_md(lalr_table(g)))           # conflict-free
print(classify(g))                    # {'LL1': False, 'LR0': False, 'SLR': False, 'LALR': True, 'CLR': True}
```

Grammar format: one nonterminal per line, symbols separated by spaces,
`ε`/`eps`/`#` for the empty string; the first left-hand side is the start symbol.

## Generator

```python
generate_grammar(seed, tier="medium", target="lalr_not_slr")   # deterministic in seed
generate_regex(seed, tier="hard")
rename_isomorphic(textbook_grammar, seed)                       # same structure, unfamiliar symbols
```

Tiers: `easy`, `medium`, `hard`, `expert` (size, ε-density, recursion).
Targets: `any`, `ll1`, `not_ll1`, `slr_not_ll1`, `lalr_not_slr`, `clr_not_lalr`, `not_clr`.
LR(1)-but-not-LALR(1) grammars almost never occur at random, so `clr_not_lalr`
plants the canonical gadget (notes Unit II, Q4) inside a random host and re-verifies the class.

Class mix of unconstrained samples (200 per tier):

| tier | LL(1) | LR(0) | SLR | LALR | none | mean LR(0) / LR(1) states |
|---|---|---|---|---|---|---|
| easy | 94 | 24 | 34 | 0 | 48 | 7.8 / 10.0 |
| medium | 16 | 9 | 14 | 3 | 158 | 15.1 / 33.2 |
| hard | 13 | 1 | 11 | 2 | 173 | 19.2 / 48.5 |
| expert | 1 | 0 | 0 | 0 | 199 | 32.3 / 139.9 |

(Classes are the *weakest* method that works; `none` = ambiguous or not LR(1).)
Use `target=` to balance classes in the benchmark.

## Verification (`pytest -q`, 32 tests, ~15 s)

**Fixed answers** checked against:
- ALSU 2e: expression grammar (12 LR(0) / 22 LR(1) / 12 LALR states; SLR table Fig. 4.37),
  `S→CC` (10 LR(1) / 7 LALR states, Fig. 4.41–4.43), `S→L=R|R` SLR conflict (Ex. 4.48),
  indirect left recursion (Ex. 4.20), `(a|b)*abb` (11-state NFA, 5-state DFA, 4-state minimal DFA).
- KITS Unit II notes, FIRST/FOLLOW Q1–Q7, including dangling-else left factoring (Q7),
  LR(1)-not-LALR (Q4) and LL(1)-not-SLR (Q5).
- IIT Kharagpur CS31003 Class Test 1 (Autumn 2026) Q1: FOLLOW sets and the two conflict cells.

**Randomized checks** (60 seeds × tiers):
- every conflict-free LL(1)/SLR/LALR/CLR parser accepts *exactly* the strings an independent
  Earley recognizer accepts (all strings up to length 4–6);
- LR(0) ⊆ SLR ⊆ LALR ⊆ CLR and LL(1) ⊆ LR(1) hold for every grammar;
- left factoring and left-recursion removal preserve the language (bounded equivalence) and
  remove what they should;
- 450 random regexes: minimal DFA ≡ subset DFA, minimization idempotent, and acceptance agrees
  with Python's `re.fullmatch` on all strings up to length 5.

## Notes on conventions (matter for grading)

- State numbering is BFS from I0, taking GOTO symbols in order of first appearance after a dot,
  which reproduces the dragon-book numbering for its standard examples. LLM answers will number
  states differently, so grading must match states by item-set content, not by index.
- `eliminate_left_recursion(g)` expands `Ai → Aj γ` only where an indirect cycle exists
  (the lecture-note answer); `strict=True` runs Algorithm 4.19 verbatim. Both are correct;
  grading should use `bounded_equivalent` + `has_left_recursion`, not string match.
- Minimal DFAs are reported as *partial* DFAs (dead state removed), matching textbook counts.

## Next steps

1. `tasks/`: prompt templates + answer parsers per task type.
2. `grade/`: structural graders (set equality for FIRST/FOLLOW, cell-wise table F1,
   item-set matching for automata, bounded equivalence for grammars and DFAs).
3. Build the dataset (difficulty tiers × target classes, plus textbook items and their isomorphic twins).
4. Run models: answer-only, step-by-step, tool-use.
