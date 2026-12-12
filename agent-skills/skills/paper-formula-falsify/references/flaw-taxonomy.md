# Taxonomy of the five hard mathematical flaws

> For each class: definition, signatures, verification method and a worked case. Use together with
> `checklist.md`. The worked cases come from an array-synthesis paper referred to as "Li2024" (the
> original skill's case study).

---

## 1. Typographical errors

**Definition:** a symbol, subscript or dimension in the formula is wrong as written and does not
match what the authors meant.

**Why it is fatal:** a reader who implements it literally gets a broken result and cannot reproduce
the paper. It is the most "basic" flaw and also the most common; the more complex the formula, the
easier it is to get an index wrong.

**Signatures:**
- every component of a vector or matrix carries the same index (it should be different elements)
- matrix products whose dimensions do not match
- summation limits that contradict the variable's domain
- transpose ᵀ, conjugate transpose ᴴ and conjugate * used interchangeably

**Verification (experiment 1, literal-implementation degradation):**
Translate the formula into code **exactly as printed**, with no charitable corrections, and look
for:
- matrix rank collapse (for example rank 1 where full rank is expected)
- dimension-mismatch errors
- numerical divergence or NaN

**Worked case, Li2024 formula (8):**
```
Paper:     b(k) = [exp(jkD₁Δu(k)), …, exp(jkD₁Δu(k))]ᵀ   <- every index is D₁
Should be: b(k) = [exp(jkD₁Δu(k)), …, exp(jkD_NΔu(k))]ᵀ   <- index D_i
```
Implemented literally, every component is equal, so b(k) reduces to `e^{...}·[1,1,…,1]ᵀ` and
F(k)=e^{...}·Σw_i. Each row of the Hankel matrix H is then a shift of a single complex exponential,
so **rank = 1**. Truncating to "the Q largest singular values" is meaningless for a rank-1 matrix,
and the method fails completely.

Numerical evidence: the correct implementation has many significant singular values (effective rank
17 in the demo case of `scripts/falsify_template.py`, so it can be sparsified); the literal
implementation has exactly one nonzero singular value.

**Grade:** CRITICAL (blocks reproduction).

---

## 2. Symbol overload and data flow

**Definition:** the same symbol means different things in different parts of the paper, or the
update and dependency relations of variables between algorithm steps are not defined.

**Why it is fatal:** the algorithm's logic breaks; the reader cannot tell which X is meant at step
k. Two reasonable readings can lead to contradictory conclusions.

**Signatures:**
- Greek letters (ε, δ, λ, α) reused with different meanings
- a variable updated inside the loop with no word on whether it feeds back upstream
- the Initialization line and the loop body use the same symbol after its meaning has changed
- the variable dependency graph has a cycle or a gap

**Verification (experiment 1 plus data-flow analysis):**
1. On paper: build a symbol / meaning / location table and look for conflicts.
2. On paper: draw the variable dependency graph and look for cycles or gaps.
3. Numerically: enumerate the reasonable readings, run each, and see which converges or is self-consistent.

**Worked case, ε in Li2024:**
```
Formula (12): ε = singular-value energy threshold, initial value 10⁻², sets the element count Q
Formula (15): ε(k) = ε(k−1)·avr(main-lobe error), an iteration factor
Algorithm 1:  step 3 uses (12) to get Q, step 5 updates ε with (15); both share one variable
```
Both readings fail:
- **Reading B (Q fixed, most likely the intent):** Q does not change, so the positions and weights
  do not change, the pattern does not change, and the main-lobe error stays at 0.08. ε falls
  monotonically by (15) but the error **never drops below δ=10⁻³: endless loop**.
- **Reading A (ε fed back into (12)):** ε falls, the threshold tightens, and Q grows monotonically
  (5 to 15): **the array keeps gaining elements, against the sparsity goal**.

Numerical evidence: under reading B the error stays at 0.08; under reading A Q rises from 5 to 15.

**Grade:** MAJOR (whether the algorithm can be executed is in doubt).

---

## 3. Constraint-goal inequivalence - the hardest to spot

**Definition:** the paper claims to optimize one objective (for example `min‖x−y‖`), but its
closed-form solution actually enforces only a weaker constraint (for example `xᵀy = const`).

**Why it is fatal:** the contribution is overstated. The paper says it "controls the sidelobes by
minimizing the distance to w_A", but mathematically that distance is never minimized.

**Signatures:**
- a claimed norm or distance minimization whose closed form is a standard LCMV (equality constraints)
- the target vector is placed inside the constraint matrix (for example `C₁=[C, w_A]`)
- a multi-objective problem solved with a single Lagrange multiplier
- no theoretical analysis of what a projection or regularization step does

**Verification (experiment 2, counterexample):**
1. Work back from the closed form to the actual constraint equations.
2. Build a point that **satisfies the constraint but violates the stated goal**.
3. If such a counterexample exists and is easy to reach, the inequivalence holds.

**Worked case, Li2024 formulas (16) and (17):**
```
Claimed:     min w_qᴴ R w_q  s.t. Cᴴ w_q = f  and  min‖w_q − w_A‖
Closed form: w_q = R⁻¹C₁(C₁ᴴR⁻¹C₁)⁻¹f₁,  C₁=[C, w_A],  f₁=[f; ‖w_A‖]
```
Worked back, the second block is `w_Aᴴw_q = ‖w_A‖`, that is `ŵ_Aᴴw_q = 1`. It **pins only the
scalar projection of w_q onto w_A** and places no constraint on the orthogonal part or the norm.

Counterexample: w_A=[1,0]ᵀ, so the constraint becomes w_q[0]=1. Then w_q=[1, T] satisfies it for
**any T, however large**, while ‖w_q−w_A‖²=T²->∞.

Numerical evidence: in an N=8 case, the paper's solution (17) gives ‖w_paper−w_A‖²=4.25, while a
true joint optimization gives ‖w_joint−w_A‖²=3.36; the closed form is **26% farther** than the real
optimum.

**Grade:** MAJOR (the math does not hold; the contribution is overstated).

---

## 4. Algorithm non-convergence

**Definition:** the iterative algorithm's termination condition cannot be reached, or key
quantities behave against the design intent during iteration.

**Why it is fatal:** the algorithm either loops forever or produces the opposite of its aim (a
"sparse" algorithm that adds elements every iteration).

**Signatures:**
- `while err ≥ δ` while err never decreases
- every update in the loop body is a constant factor (nothing really changes)
- an iteration variable converges monotonically to a value that does not satisfy the termination condition
- a key count (elements, dimension) changes monotonically with iteration

**Verification (experiment 1, run the iteration and plot):**
1. Implement the loop exactly as the algorithm states.
2. Record err, ε, Q and other key quantities at each step.
3. Plot each quantity against k and see whether it converges as intended.

**Worked case, Li2024 Algorithm 1** (same root as the ε overload in class 2):
- Reading B: err(k) stays at 0.08 while ε(k) falls from 1e-2 to 2e-10; err<δ=1e-3 is never met -> **endless loop**.
- Reading A: Q(k) rises 5, 6, 7, … 15, directly contradicting the "sparse synthesis" goal.

**Grade:** MAJOR (whether the algorithm can be executed is in doubt).

---

## 5. Dimensional and domain inconsistency

**Definition:** the two sides of an equation have different physical units, or different
mathematical domains are mixed (dB and linear, real and complex, power and amplitude).

**Why it is fatal:** the formula is physically meaningless, or numbers are off by orders of
magnitude. Authors overlook it easily because the formula "looks" right.

**Signatures:**
- a dB quantity added to or subtracted from a linear one
- power (squared) and amplitude mixed in one term
- an inner product of complex vectors with a plain transpose (it should be the conjugate transpose)
- an undeclared or inconsistent normalization reference
- extreme thresholds (a −95 dB null, a 10⁻⁶ error) with no engineering justification

**Verification (experiment 3, recompute with the paper's parameters, plus engineering judgment):**
1. Label every quantity with its units and domain.
2. Plug in the paper's parameters and check that both sides have the same order of magnitude.
3. For extreme values, add a check (for example whether a −95 dB null survives finite snapshots).
   For claims about a physical structure (bandwidth, isolation, efficiency), a full-wave simulation
   (Fairbeam/openEMS) via `em-verification` shows what the geometry actually achieves.

**Worked case, Li2024 formula (6):**
```
|F_d(θ) − w_qᴴa₁(θ)| ≤ δ=0.001
```
- If F_d is a dB pattern (the plot's axis is in dB), the left side subtracts linear from dB: the units do not match.
- If F_d is linear, δ=10⁻³ corresponds to roughly −60 dB error, which is very strict.
- The paper does not state the domain of F_d, so the reader cannot tell.

**Grade:** MINOR (needs clarification from the authors; it may be unclear wording rather than an error).

---

## Cross-class notes

- One flaw often triggers several classes: the ε overload in Li2024 is both class 2 (symbol overload) and class 4 (non-convergence).
- Classes 1 (typo) and 3 (constraint inequivalence) are the most dangerous: the first blocks reproduction, the second destroys the novelty claim.
- Class 5 (dimensions) is the easiest to miss because it "looks right" on paper; always check it with numbers.
- After finding a class 3 inequivalence, ask the class 4 question: what will this wrong constraint make the algorithm do?
