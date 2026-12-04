---
name: paper-formula-falsify
description: Finds hard mathematical flaws in a paper's key formulas by paper-and-pencil audit plus numerical falsification. Targets five flaw classes (typos, symbol overload, constraint-goal inequivalence, non-converging algorithms, dimension/domain errors) and grades each finding CRITICAL, MAJOR, MINOR or CLEARED. Use it before reproducing a paper, when self-checking your own derivations before submission, or to add a math layer to a critical review. Triggers include "falsify this formula", "check the derivation", "is this equation right", "does this closed form hold", "can't reproduce the paper", "dimension check", "does the algorithm converge", "formülü doğrula", "türetme doğru mu", "bu denklem tutuyor mu", "makaleyi yeniden üretemiyorum", "formülde hata var mı".
---

# Paper formula falsification: finding hard mathematical flaws

Adapted from cst-paper-sim-skills by Neil2DP (MIT); see agent-skills/NOTICE.md.

## Purpose

Answer one sharp question: **do this paper's core formulas actually hold up mathematically?**

The point is not whether a formula looks elegant, but to test it by hand and by code: does a
literal implementation break, does the closed-form solution really equal the stated objective,
does the algorithm's loop ever terminate. In review and reproduction, the most damaging problem is
often not a mediocre method but a **hard flaw in a core formula**, such as an unproven constraint
equivalence hiding behind the words "comparable performance".

## When to use it

| Situation | Value |
|-----------|-------|
| **Before reproducing a paper** | Clear the formula minefield first instead of losing hours of full-wave simulation (Fairbeam/openEMS) or scripting to a typo. One paper had a subscript typo in its steering vector; copied literally, the matrix collapsed to rank 1. |
| **Self-check before submission** | Run your own core derivations through the audit so a reviewer does not find the typo or the non-equivalent constraint. |
| **Critical review** | Pair with a broad reviewer pass (logic, statistics, novelty); this skill adds the **math layer**. |
| **Finding a contribution** | A confirmed flaw (for example a structural SINR loss in a two-stage decomposition) is often a publishable angle; hand it to `em-innovation`. |

Scope: any paper with formulas that can be checked numerically, such as antennas and EM, signal
processing, control, optimization, communications and ML theory.

## The five flaw classes (summary; details in `references/flaw-taxonomy.md`)

| Class | In one line | Typical symptom |
|-------|-------------|-----------------|
| **1. Typo** | Wrong subscript, superscript or symbol | Literal implementation collapses to rank 1 |
| **2. Symbol overload** | One symbol means different things in different places | Data flow between algorithm steps is undefined |
| **3. Constraint-goal inequivalence** | Closed form does not achieve the stated objective | "min ‖x−y‖" actually pins only one scalar projection |
| **4. Non-convergence** | Loop termination condition is unreachable | Element count grows every iteration, against the sparsity goal |
| **5. Dimension / domain** | The two sides differ in units, or dB is mixed with linear | A dB pattern is subtracted from linear weights |

## Four-step workflow

```
Step 1 locate load-bearing formulas -> Step 2 three-view paper audit -> Step 3 numerical falsification -> Step 4 report
```

### Step 1: Locate the load-bearing formulas

Read the whole paper and pick **2 to 4 load-bearing formulas**. A formula qualifies if any of these
is true:
- it is a core step of the algorithm (a Hankel construction, an MVDR closed form);
- it carries the claimed novelty (a newly introduced constraint or tuning factor);
- it decides reproducibility (a steering vector, a matrix construction, a feed or port model).

**Do not check every formula.** Skip reviewed background formulas and standard definitions
(transpose and conjugate notation). Focus on the few that would bring the paper down if wrong.

Output: a list of load-bearing formulas (number, one-line role, section).

### Step 2: Three-view paper audit

Run each load-bearing formula through the 23 items in `references/checklist.md`, from three views.

**View A, symbol consistency** (fastest, widest coverage)
- Does a symbol mean different things in different places (the overloaded ε pattern)?
- Are subscripts or superscripts mistyped? Are summation and integration limits consistent?
- Is the variable data flow between algorithm steps clear?

**View B, dimension and domain consistency**
- Do both sides of each equation have the same units?
- Are dB and linear mixed? Real versus complex domain?
- Is the normalization reference stated?

**View C, constraint and objective equivalence** (the deepest flaws hide here)
- If you work back from the closed form to its constraints, are they the stated objective?
- The paper claims `min ‖x−y‖`; does it actually implement only one equality constraint?
- What does the projection or regularization step really do mathematically?

Output: a list of suspicions (formula number, view, the specific question, provisional severity).

### Step 3: Numerical falsification

**Hard rule: every MAJOR or CRITICAL suspicion needs at least one numerical experiment before it
is graded.**

Paper intuition can be wrong. In one real case a paper audit concluded that a wide-null projection
damaged the main beam; the numerical check showed a main-beam loss of only 0.006 dB (CLEARED).
Numerics are not an optional confirmation; they are a precondition for grading.

Copy `scripts/falsify_template.py` into the working folder (as `falsify_<formula>.py`) and fill it
in for each suspicion. Four standard experiments:

| Experiment | Goal | Fits suspicions of type |
|------------|------|-------------------------|
| **1. Literal-implementation degradation** | Code the formula exactly as printed; look for rank collapse or divergence | Typos (for example D₁ versus Dᵢ) |
| **2. Counterexample** | Find a point that satisfies the constraint but violates the goal | Constraint inequivalence |
| **3. Recompute with the paper's parameters** | Run with the paper's values and check the claimed numbers | Dimension errors, novelty claims |
| **4. Parameter sensitivity sweep** | Sweep one key parameter to expose unreported limits | Unreported validity limits |

Output: `falsify_<formula>.py`, a numerical table and PNG plots.

**Minimal principle:** use the smallest array or lowest dimension that shows the problem (a
counterexample with N=2 is enough; N=20 is not needed). The aim is to falsify or clear, not to
reproduce the paper in full. When the question is about physical behavior rather than algebra (for
example whether a claimed bandwidth or coupling level is plausible), hand it to `em-verification`
or `paper-reproduction` for a full-wave simulation (Fairbeam/openEMS).

### Step 4: Report

Write `formula_audit_report.md`:

```markdown
# <Paper title>: formula falsification report

## Load-bearing formulas
| No. | Role | Section |
|...(2 to 4)

## Flaws found
### [Severity] Formula (X): one-line title
- **Paper claims**: quoted excerpt
- **Actual problem**: mathematical argument
- **Numerical evidence**: result of experiment N (table or plot)
- **Impact**: on reproduction and on the novelty claim
- **Recommendation**: erratum, missing proof, or rewording

## Reproduction warnings (if you reproduce this paper)
- Do not copy formula (X) literally; use ... instead
- Run the ε mechanism with a fixed threshold first; add the adaptive version later

## Grading summary
| Formula | Class | Severity | Numerically verified? |
|...(one row per finding)
```

## Severity grades

| Grade | Meaning | Typical case | Action |
|-------|---------|--------------|--------|
| **CRITICAL** | Blocks reproduction; the algorithm cannot run | Typo causing rank collapse | Erratum required |
| **MAJOR** | Math does not hold; novelty is overstated | Constraint inequivalence; symbol overload causing an endless loop | Needs a proof or rewording |
| **MINOR** | Unreported limit or parameter sensitivity | Sidelobe rise from the projection not discussed | Add a discussion |
| **CLEARED** | Checked and confirmed sound | Projection is safe at the paper's parameters | Correct the provisional grade and say so |

**CLEARED matters.** It records "checked, no problem", so nobody re-suspects the same formula, and
it honestly shows when numerics overturn a paper-and-pencil worry.

## Key discipline

1. **Numerics are a precondition for MAJOR and CRITICAL.** Without a numerical run, a paper
   finding can only be a "suspicion (to verify)".
2. **Stay on the load-bearing formulas.** Two to four core formulas are enough.
3. **Give an actionable recommendation for every flaw**: what the erratum should say, which proof
   is missing, how to reword. "Something is wrong" is not enough.
4. **Record CLEARED honestly.** When numerics overturn a paper worry, write "provisional X,
   CLEARED after numerical check". This is where the skill's credibility comes from.
5. **Report what you ran.** Numerical experiments are your own code, not the authors'; state the
   assumptions you made where the paper was ambiguous.

## Inputs and outputs

**Input:** the paper PDF, or formulas already extracted (use `paper-parser` first to get structured
formulas and variable meanings).

**Outputs** (in the working folder):
- `formula_audit_report.md`: the human-readable report
- `falsify_*.py`: reusable numerical experiment scripts
- `*.png`: plots (degradation curves, counterexample comparisons, sensitivity sweeps)

## Related skills

| Relation | Skill | Note |
|----------|-------|------|
| Upstream | `paper-parser` | Extracted formulas and variable meanings are this skill's input |
| Parallel | a broad reviewer pass | Covers logic, statistics and novelty; this skill adds the math layer (see `references/two-stage-review-workflow.md`) |
| Downstream | `paper-reproduction`, `em-verification` | Once the math is settled, reproduce or verify in a full-wave simulation (Fairbeam/openEMS) |
| Downstream | `em-innovation` | A confirmed flaw can become a research contribution |
| Downstream | `result-report` | For a combined write-up with simulation results |
| Tool | sympy (if installed) | For heavy symbolic simplification |

## Reference files

- `references/checklist.md`: the 23-item checklist (five groups; each item says what to check,
  how, and the red flags).
- `references/flaw-taxonomy.md`: definitions, signatures, verification methods and worked cases for
  the five flaw classes.
- `references/two-stage-review-workflow.md`: how to split a review between a broad reviewer pass
  (finds suspicions) and this skill (numerical evidence), so paper-only intuition is not reported as
  a hard flaw.
- `scripts/falsify_template.py`: the numerical falsification template (four experiment skeletons;
  numpy, scipy and matplotlib only). Run `python falsify_template.py --help`.
