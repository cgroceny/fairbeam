# Formula falsification checklist (23 items)

> Run each load-bearing formula through these items. When a red flag appears, dig in and verify
> numerically with `scripts/falsify_template.py`.
> Each item lists **What to check**, **How** and **Red flags**. Key items carry a worked anchor from
> an array-synthesis paper referred to here as "Li2024" (the original skill's case study).

---

## 1. Typos (5 items)

### [T1] Subscript and superscript consistency
- **What to check:** whether vector component indices are right (`x_1` written where `x_i` is meant)
- **How:** on paper. Expand the vector and see whether each component refers to a different element
- **Red flags:** a steering vector or summation kernel in which every component has the same index
- **Li2024 anchor:** formula (8) `b(k)=[e^{jkD_1Δu}, …, e^{jkD_1Δu}]ᵀ` uses D₁ in every entry; it
  should be Dᵢ. Implemented literally, the Hankel matrix collapses to rank 1 and the method fails ->
  **CRITICAL**

### [T2] Summation and integration limits
- **What to check:** whether the limits of Σ and ∫ match the variable's domain, and whether terms are missing
- **How:** on paper. Substitute the boundary values and check they make sense
- **Red flags:** summation limits that do not match the matrix size; reversed integration limits

### [T3] Matrix dimensions
- **What to check:** whether matrix products are dimensionally consistent (in A_{m×n}·B_{n×p}, the n must match)
- **How:** on paper. Label every matrix with its size and walk the product chain
- **Red flags:** contradictory size labels (for example J given as both (B−1)×B and B×(B−1))

### [T4] Transpose and conjugate symbols
- **What to check:** whether ᵀ, ᴴ and * are used correctly, especially in inner products `wᴴa` versus `wᵀa` versus `w*a`
- **How:** on paper. Complex quantities need the conjugate transpose ᴴ; real ones use ᵀ
- **Red flags:** a complex weight vector with a plain transpose ᵀ in an inner product

### [T5] Constants and initial values
- **What to check:** whether thresholds, initial values and tolerances have sensible magnitudes
- **How:** on paper and numerically. Plug in a typical case and see whether it is too strict or too loose
- **Red flags:** δ=10⁻³ used in the dB domain (very loose) or in the linear domain (about −60 dB, very strict)

---

## 2. Symbol overload and data flow (4 items)

### [O1] One symbol, several meanings
- **What to check:** whether a symbol (especially Greek letters ε, δ, λ, α) means different things in different formulas
- **How:** on paper. Read the whole paper and build a symbol / meaning / location table
- **Red flags:** one ε that is both an energy threshold (a scalar, 10⁻²) and an iteration factor (updated dynamically)
- **Li2024 anchor:** ε in formula (12) is the singular-value energy threshold (it sets the element
  count Q); in formula (15) it is the main-lobe tolerance iteration factor. Steps 3 and 5 of
  Algorithm 1 share the variable, and the data flow is undefined -> **MAJOR**

### [O2] Variable data flow between algorithm steps
- **What to check:** whether every variable's source and destination in the algorithm are clear (is the dependency graph closed?)
- **How:** on paper. Draw the variable dependency graph and mark who updates whom
- **Red flags:** step k uses a variable updated in step k−1, but the paper does not say whether it feeds back upstream
- **Li2024 anchor:** does the updated ε feed back into formula (12)? If yes, Q grows monotonically
  (against sparsity); if no, the loop never ends -> **MAJOR**

### [O3] Iteration update rules
- **What to check:** whether `x(k) = f(x(k−1))` is monotonic, bounded and convergent
- **How:** numerically. Run 20 iterations and plot x(k)
- **Red flags:** the update contains `*err` while err does not go to 0, so x falls monotonically but never reaches the threshold

### [O4] Initial and dynamic values mixed
- **What to check:** the algorithm says "initial ε=10⁻²" but the loop changes ε; is the next "initial" value still 10⁻²?
- **How:** on paper. Separate ε_init (fixed) from ε(k) (dynamic)
- **Red flags:** the algorithm's Initialization line and its loop body use the same symbol

---

## 3. Constraint and objective equivalence (5 items) - the deepest flaws hide here

### [E1] Working back from the closed form to its constraints
- **What to check:** take the standard LCMV solution `w=R⁻¹C(CᴴR⁻¹C)⁻¹f`, work back to the constraint equations, and see what C and f actually mean
- **How:** on paper and numerically. Expand C and f and state what each constraint block really means
- **Red flags:** a claimed multi-objective optimization whose closed form can only achieve part of it
- **Li2024 anchor:** formula (17) `C₁=[C, w_A], f₁=[f; ‖w_A‖]`. Worked back, the second block is
  `w_Aᴴw_q=‖w_A‖` (a scalar), which pins only the projection of w_q onto w_A and is **not** the
  claimed `min‖w_q−w_A‖` -> **MAJOR**

### [E2] "min ‖x−y‖" versus an equality constraint
- **What to check:** whether a claimed norm minimization actually reduces to a single equality constraint
- **How:** numerically (experiment 2, counterexample). Build a point that satisfies the constraint while ‖x−y‖ is arbitrarily large
- **Red flags:** scalar constraints like `w_Aᴴw_q=‖w_A‖`, which leave the orthogonal component free
- **Li2024 anchor:** counterexample w_A=[1,0]; w_q=[1,T] satisfies the constraint for every T, yet ‖w_q−w_A‖²=T²->∞

### [E3] What a projection or regularization really does
- **What to check:** after a projection such as `w_p=(I−ΓΓᴴ)w_q`, do the main beam and the constraints still hold?
- **How:** numerically (experiment 3). Compute `w_pᴴa(θ₀)` and check whether it still equals 1
- **Red flags:** the projection subspace is not orthogonal to the main-beam direction
- **Li2024 anchor:** after formula (23), `w_pᴴa(θ₀)=1.0007` (only 0.006 dB loss at the paper's
  parameters, CLEARED), but with null spacing of 10° or less the sidelobes rise by 3 to 6 dB, which
  the paper does not report (MINOR)

### [E4] Equivalence of a multi-objective split
- **What to check:** whether splitting a joint problem `min f(x) s.t. g(x), h(x)` into two stages introduces an irreversible loss
- **How:** numerically. Compare the objective value of the two-stage solution with the joint optimum
- **Red flags:** the first stage ignores information the second stage needs (for example sparse synthesis that ignores interference)
- **Li2024 anchor:** the two-stage SINR is 0.7 to 1.1 dB below the joint SDR solution (a structural
  loss the authors describe as "comparable")

### [E5] KKT and optimality conditions
- **What to check:** whether the claimed optimum satisfies the KKT conditions (for differentiable problems) or complementary slackness
- **How:** on paper. Differentiate the Lagrangian and check the stationarity conditions
- **Red flags:** the closed form does not match the standard KKT result

---

## 4. Algorithm convergence (4 items)

### [C1] Reachability of the termination condition
- **What to check:** whether err in `while err ≥ δ` can actually fall below δ
- **How:** numerically (experiment 1). Run the iteration, plot err(k), see whether it converges
- **Red flags:** err stays constant across iterations (because what it depends on does not change) while δ is smaller -> endless loop
- **Li2024 anchor:** under reading B (Q fixed), the main-lobe error stays at 0.08 while δ=10⁻³, so the loop never converges -> **MAJOR**

### [C2] Monotonicity of variable updates
- **What to check:** for updates like `ε(k)=ε(k−1)·err`, does ε move monotonically toward the intended value?
- **How:** numerically. Plot ε(k)
- **Red flags:** ε falls monotonically while err does not, so ε->0 with err unchanged

### [C3] Endless-loop detection
- **What to check:** is there a cycle where A's update depends on B and B depends on A?
- **How:** on paper. Draw the dependency graph and look for cycles
- **Red flags:** nothing in the loop body really changes (every update is a constant factor)

### [C4] Sizes and counts that change with iteration
- **What to check:** whether the element count Q or a matrix size changes across iterations, and whether that makes sense
- **How:** numerically. Record Q(k)
- **Red flags:** Q grows monotonically, contradicting a sparsity or dimension-reduction goal
- **Li2024 anchor:** under reading A (ε fed back), Q grows from 5 to 15; the array keeps gaining elements -> **MAJOR**

---

## 5. Dimension and domain consistency (5 items)

### [D1] Units on both sides
- **What to check:** in `F = wᴴa`, the left side is a field or pattern and the right side is weights times a steering vector; do the units match?
- **How:** on paper. Label every quantity with its units
- **Red flags:** power (squared) on one side and amplitude on the other

### [D2] dB and linear mixed - a frequent error
- **What to check:** is the pattern F_d in dB or linear? Are the two quantities being subtracted in the same domain?
- **How:** on paper and numerically. Look at the plot's vertical axis and the magnitude of δ
- **Red flags:** cross-domain differences such as `|F_d(dB) − wᴴa(linear)| ≤ δ`
- **Li2024 anchor:** formula (6) `|F_d(θ) − w_qᴴa₁(θ)| ≤ δ=0.001`; if F_d is in dB the units do not match (MINOR, to be confirmed)

### [D3] Real versus complex domain
- **What to check:** does the power `wᴴRw` of a complex weight use the conjugate transpose? After a unitary transform, is the matrix declared real?
- **How:** on paper
- **Red flags:** complex matrix operations without conjugation, or a claim of "transformed to a real matrix" with no transform given

### [D4] Normalization reference
- **What to check:** for relative quantities such as SLL or gain, what is the reference (main-lobe peak? overall array maximum?)
- **How:** on paper. Read the figure captions and the formulas
- **Red flags:** different figures use different SLL references

### [D5] Plausibility of absolute thresholds
- **What to check:** whether extreme values (a −95 dB null, a 10⁻³ error) are achievable in practice
- **How:** numerically and by engineering judgment. Add finite snapshots or quantization noise and see whether it still holds; for physical claims, a full-wave simulation (Fairbeam/openEMS) can show what a real structure achieves
- **Red flags:** a reported −95 dB null without saying "ideal, known covariance"
- **Li2024 anchor:** a −95.4 dB null in experiment 3 is not labeled "ideal conditions"; with finite snapshots, practice is usually limited to about −40 to −60 dB (MINOR)

---

## Usage advice

- **You do not need every item.** Skim the "What to check" lines of all 23, then dig into the ones
  that fit the paper. Theory papers lean on groups 3 and 5; optimization-algorithm papers on 2 and
  4; simulation papers on 1 and 5.
- **At most five minutes on paper per item.** If nothing shows up on paper, mark it "to verify
  numerically" and move on.
- **Batch the numerics.** Collect all "to verify numerically" items and verify them in one script.
