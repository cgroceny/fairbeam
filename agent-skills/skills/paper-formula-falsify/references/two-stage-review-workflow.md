# Two-stage review: broad screening for suspicions, then deep numerical verification

> The problem this solves: a broad reviewer pass (a general paper-review skill, a multi-role
> adversarial review, or a structured human review) can assign MAJOR or CRITICAL **without numerical
> evidence**, on paper intuition alone. That is the root of the complaint that adversarial review is
> "too harsh" or nitpicky.
>
> The fix is not to lower the bar (that throws out the baby with the bathwater) but to **attach an
> evidence threshold to criticism**. In this workflow the broad pass provides breadth and
> `paper-formula-falsify` provides the evidence.

---

## Division of labor

```
Stage 1: broad reviewer pass   ->  screen for suspicions (logic, statistics, novelty)
        | hands over a "suspicion list"
Stage 2: paper-formula-falsify ->  deep numerical verification (math layer, with an evidence threshold)
        | outputs
Final grading: only MAJOR/CRITICAL findings that passed stage 2 are accepted
```

**Hard rule:** a MAJOR or CRITICAL from stage 1 is **a suspicion, not a grade**. It is accepted only
after stage 2 numerical verification (a counterexample, a degradation check, or a rigorous
derivation). Anything not verified in stage 2 is marked "to verify".

---

## Why split it this way

| Aspect | Broad reviewer pass | paper-formula-falsify |
|--------|---------------------|-----------------------|
| **Coverage** | Wide (logic, statistics, novelty, cross-discipline, devil's advocate) | Narrow (2 to 4 load-bearing formulas only) |
| **Evidence threshold** | None (paper intuition is enough to grade) | **Yes** (MAJOR/CRITICAL require numerics or a counterexample) |
| **Flaws it finds** | Broken logic, misused statistics, overstated novelty, cherry-picking | Formula typos, constraint inequivalence, non-convergence, dimension errors |
| **What it misses** | Mathematical flaws (it does not touch derivations) | Logic and statistics problems (it does not review the argument) |
| **False-positive rate** | Higher (idealized standards such as "sample size too small") | Low (numbers do not lie) |

**Complementary:** stage 2 fills in the mathematical flaws that stage 1 misses and falsifies stage
1's paper intuitions. Together they are both broad and accurate.

---

## The workflow in detail

### Stage 1: broad screening

**Input:** the paper PDF.

**What to do:** run the broad review as usual (for example editor plus methodology, domain,
cross-discipline and devil's-advocate roles) and collect the reports and the editorial verdict.

**Key adjustment: demote grades to suspicions.** After reading the stage 1 output, **do not accept
its MAJOR/CRITICAL grades directly**. Treat them as candidate suspicions and route them:

| Stage 1 issue type | Handling |
|--------------------|----------|
| **Math / formula** (typos, constraints, convergence, dimensions) | -> **must go to stage 2**. This is paper-formula-falsify's home ground; stage 1 has no numerical tools, so its grade is not reliable. |
| **Logic / statistics** (causal inference, p-hacking, sample bias) | Stage 1 handles it (its strength); if a numerical recomputation is involved, send it to stage 2. |
| **Novelty / wording** (novelty boundaries, literature coverage, terminology) | Stage 1 handles it. No numerical evidence needed. |
| **Physical performance** (claimed bandwidth, gain, isolation) | Send to `em-verification` or `paper-reproduction` for a full-wave simulation (Fairbeam/openEMS). |

**Output:** a suspicion list (formula number, question, stage 1's provisional severity, marked "to
verify in stage 2").

### Stage 2: deep numerical verification (paper-formula-falsify)

**Input:** the math/formula items from the stage 1 suspicion list.

**What to do:** run the four-step workflow of paper-formula-falsify:
1. Locate the load-bearing formulas (already identified by stage 1; use them directly).
2. Three-view paper audit (symbols, dimensions, constraint equivalence).
3. **Numerical falsification** (what stage 1 cannot do, and the core value).
4. Report.

**Three possible outcomes:**

| Outcome | Meaning | Accepted? |
|---------|---------|-----------|
| **CRITICAL / MAJOR (with numerical evidence)** | Numerics confirm the flaw | Yes; can go into a comment or a reproduction warning |
| **CLEARED** | Numerics overturn the paper intuition | Yes; record explicitly "reviewed, no problem" |
| **To verify** (stage 1 intuition not confirmed by numerics) | Stage 2 was not run or was inconclusive | Not accepted as a grade; keep as an observation only |

### Final summary

Merge the two stages, **with stage 2's grades taking precedence**:

```
Final report = stage 1 conclusions on logic, statistics and novelty
             + stage 2 conclusions on the math layer (with numerical evidence)
             + the CLEARED list (so nobody re-suspects the same formulas)
```

---

## When to start stage 2

**Always** (high risk of math flaws):
- the paper has core algorithmic formulas (optimization, iteration, matrix operations)
- you plan to reproduce the paper (a flaw would waste your time and simulation runs)
- you plan to write a comment on it or use it as a comparison baseline
- the devil's-advocate role in stage 1 gave a CRITICAL on paper grounds only

**Optional:**
- pure surveys or purely conceptual papers (no core algorithmic formulas)
- reading only for ideas (the `em-innovation` path fits better)
- every stage 1 issue is about novelty or wording, with no math content

---

## Li2024 case (how this workflow was validated)

| Stage | Finding | Grade |
|-------|---------|:-----:|
| Stage 1, devil's advocate | Typo in (8), constraint inequivalence in (17), ε overload in (15) (all paper intuition) | Suspicion |
| Stage 2, experiment 1 | (8): correct implementation keeps a high rank; the literal one has rank 1 | **CRITICAL**, verified |
| Stage 2, experiment 2 | (17): counterexample w_q=[1,T] satisfies the constraint yet ‖w−w_A‖²=T² | **MAJOR**, verified |
| Stage 2, sub-check 2b | (15): both readings of ε loop forever or grow monotonically | **MAJOR**, verified |
| Stage 2, experiment 3 | (23): main-lobe loss after projection only 0.006 dB | **CLEARED** (overturns the paper intuition) |

**The key point:** stage 2 reversed stage 1's concern about formula (23). Stage 1 alone could never
reach that conclusion; it would have reported a MAJOR that is in fact safe at the paper's
parameters.

---

## Common misuses

| Misuse | Consequence | Correct approach |
|--------|-------------|------------------|
| Run only stage 1 and accept its MAJOR/CRITICAL | Paper intuition reported as hard flaws (the nitpicking problem) | Math issues must go to stage 2 |
| Skip stage 1 and run only stage 2 | Logic, statistics and novelty issues are missed | Stage 1 is the broad screen; do not skip it |
| Stage 2 returns CLEARED but stage 1's MAJOR is kept | The report contradicts itself | **Stage 2 wins**; stage 1's provisional grade is void |
| Use stage 2 to judge logic or novelty | Outside its competence (it only understands formulas) | Leave logic and novelty to stage 1 |

---

## In one sentence

**Stage 1 searches wide, stage 2 nails it down.** Rigor in adversarial review is not the problem;
criticism without an evidence threshold is. Stage 2's numerical rule locks stage 1's grades, keeping
the ability to find real flaws while filtering out paper-only nitpicks.
