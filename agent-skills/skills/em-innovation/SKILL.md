---
name: em-innovation
description: Cross-analyzes several antenna/RF/EM papers to find research gaps, method crossovers and directions for improvement, then structures your contribution so it can go straight into an Introduction or Related Work draft. Use it when you have read a set of papers and want to know what new work is possible, need to argue that an idea is novel, or want to position your work against prior art. Triggers include "find innovation points", "find the research gap", "compare these papers", "what can I improve", "what should I do next", "what is my contribution", "write the related work", "inovasyon noktası bul", "araştırma boşluğu", "bu makaleleri karşılaştır", "ne geliştirebilirim", "katkım ne".
---

# Innovation points: cross-analysis of multiple papers

Adapted from cst-paper-sim-skills by Neil2DP (MIT); see agent-skills/NOTICE.md.

## Goal

Combine several papers to find research entry points that are actually worth pursuing, then lay out
your contribution in a structured way that can be used directly in a paper's Introduction and
Related Work.

## When to use it

- You have read N papers and want to find something new you can do.
- You have a vague idea and need to argue systematically that it is novel.
- You want to pin down how your contribution relates to existing work, so you do not reinvent the wheel.
- You need to write the Introduction or Related Work section.

## Workflow

```
Your paper set -> extract each method -> comparison matrix -> find gaps and openings -> structured contribution
```

### Step 1: Go through each paper

For each paper, extract:
- the problem it solves (one sentence)
- the method, architecture or structure used
- the key performance figures (frequency, gain, bandwidth, efficiency, size and so on)
- limitations (those the authors state, plus those you see)
- the boundaries of where it applies

Use `paper-parser` first to pull the parameters out of each paper. If a key formula looks doubtful,
run it through `paper-formula-falsify`; a confirmed flaw is often a contribution in itself.

### Step 2: Comparison matrix

Put the papers side by side in one table:

| Aspect | Paper A | Paper B | Paper C | Paper D |
|--------|---------|---------|---------|---------|
| Problem | Wideband | High gain | Miniaturization | Low sidelobes |
| Method | Stacked parasitics | EBG structure | Meander line | Unequal feed network |
| Frequency | 28 GHz | 30 GHz | 24 GHz | 28 GHz |
| Bandwidth | 15% | 8% | 20% | 10% |
| Gain | 5 dBi | 12 dBi | 4 dBi | 8 dBi |
| Size | 2λ×2λ | 4λ×4λ | 0.8λ×0.8λ | 3λ×3λ |
| Limitation | Tall profile | Large | Low gain | Complex feed |

(Illustrative values. Fill the real matrix only from what the papers report, and note where a
figure was read off a plot rather than stated.)

### Step 3: Find gaps and openings

Look systematically along these dimensions:

**Method crossover**
- Can A's method work in B's setting?
- Can combining two methods solve several problems at once?
- Example: A's wideband technique plus C's miniaturization idea -> a wideband miniaturized antenna?

**Breaking a trade-off**
- Most papers accept "wider band -> less gain -> larger size".
- Is there a way to break that trade-off?
- Example: a metasurface that gives both wider bandwidth and smaller size?

**Moving to a new application**
- The method was shown at mmWave; does it work at lower or higher frequencies?
- Can it move from radar to communications?
- Example: carry a 5G 28 GHz design over to 60 GHz WiFi.

**Bringing in a new tool**
- The field designs with classical methods.
- Could AI, reinforcement learning or other optimizers improve performance or speed up design?
- Example: optimize an array layout with reinforcement learning instead of a classic genetic algorithm.

**Filling gaps in parameter space**
- Papers cluster in one band, power level or size range.
- Your application needs a different range.
- Example: most papers treat normal power levels; high-power antenna design is barely covered.

### Step 4: Check candidate ideas quickly in Fairbeam

Before investing in an idea, get a first-order answer from a full-wave simulation
(Fairbeam/openEMS):
- Use `paper-reproduction` to rebuild the closest baseline paper, so you start from a design that
  matches published results.
- Change the one thing your idea changes, then use the Fairbeam MCP `parameter_sweep` tool on the
  key dimension to see whether the expected trend (more bandwidth, better isolation, smaller size)
  shows up at all.
- Prefer coarse meshes for these quick looks and run one simulation at a time; use
  `fairbeam-modeling-guide` for modeling choices and `em-verification` before trusting a result.
- Treat the outcome as a feasibility signal, not a result to publish. Results are simulations, not
  measurements; say so wherever they are quoted.

### Step 5: Structure the contribution

Organize the contribution in the order a paper argues it:

```markdown
## Structured contribution

### 1. Background and problem (what and why)
- What does existing work solve?
- What remains unsolved? (the research gap)

### 2. Contribution summary
- Contribution 1: ...
- Contribution 2: ...
- Contribution 3: ...

### 3. Relation to existing work (how we differ)
| Existing work | Similarity | Fundamental difference |
|---------------|------------|------------------------|
| [Ref 1] | ... | ... |
| [Ref 2] | ... | ... |

### 4. Technical feasibility
- Theory: which formula or principle says this path works
- First estimate: analytical estimate and/or a quick Fairbeam sweep (state mesh and settings)
- Key risks: what must be verified first

### 5. Expected improvement
- Metric 1: from xx to yy (zz% better), marked as target or as simulated
- Metric 2: from xx to yy

### 6. Venue fit
- Which level of journal the novelty and scope suit
- For example IEEE AWPL (letters), IEEE TAP (full papers), or others
```

## Integrity rules for drafted text

- **Cite real papers only.** Every reference in `intro_draft.md` must be a paper the user provided
  or one you can identify with full bibliographic data (authors, title, venue, year, DOI where
  available). Never invent a reference, an author, a DOI or a page number. If a claim needs a
  citation you do not have, write `[citation needed]` and tell the user.
- **Never invent results.** Report only numbers stated in the papers or produced by a simulation
  you actually ran. Expected improvements are targets and must be labeled as such.
- Keep the user's idea as the user's idea: present options and evidence, and let the user decide
  which contribution to claim.

## Outputs

- `innovation_analysis.md`: the full cross-analysis and the structured contribution
- `comparison_matrix.yaml`: the comparison matrix
- `intro_draft.md` (optional): an Introduction / Related Work draft, following the integrity rules above

## How it works with the other skills

```
em-innovation        -> "think":  find the direction
paper-parser         -> "read":   break down each reference paper
paper-formula-falsify-> "check":  test the key formulas of the baseline papers
paper-reproduction   -> "do":     rebuild the baseline and try the idea in Fairbeam
em-verification      -> "verify": confirm the idea really works in simulation
result-report        -> "report": write up the simulated evidence
```
