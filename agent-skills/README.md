# Fairbeam research skills

Agent skills for reproducing antenna and RF papers with Fairbeam. An AI coding assistant
(Claude Code, Codex or another client that reads Agent Skills) uses them together with
Fairbeam's MCP server (`fairbeam mcp`, see [docs/MCP.md](../docs/MCP.md)): it reads a paper,
builds the design in Fairbeam, simulates it with openEMS on your machine and compares the result
with the paper.

These skills are experimental. Distinguish solver output from imported data and published
measurements when interpreting a comparison. The engineer decides which deviations are acceptable.

## Skills

| Skill | What it does |
| --- | --- |
| `paper-reproduction` | The whole workflow: paper → model spec → formula check → closed-form estimate → Fairbeam design → check, picture and run estimate → simulation → comparison → report |
| `paper-parser` | Extracts dimensions, materials, ports, band, reported results and unstated assumptions from a paper and its figures into `model_spec.yaml`, and maps it to a Fairbeam design |
| `paper-formula-falsify` | Screens the formulas a design rests on for typos, overloaded symbols, non-equivalent constraints, non-converging algorithms and unit or dB/linear mistakes |
| `fairbeam-modeling-guide` | Ports, boundaries, mesh and simulation settings in Fairbeam/openEMS, and how to translate a CST or HFSS setup from a paper |
| `em-verification` | Puts the paper, the closed-form estimate and the simulation side by side and traces deviations to their likely causes |
| `result-report` | Turns results and sweeps into a Markdown report with tables and plots |
| `em-innovation` | Cross-reads several papers for research gaps and candidate ideas |

## Requirements

- Fairbeam with its MCP server registered in your assistant. The app shows the command under
  **Settings › AI assistants (MCP)**; `fairbeam mcp --print-config` prints it too.
- For `render_design` and `estimate_run`, a Fairbeam version that has them (0.9.0 or later).
- The scripts in `result-report` and `paper-formula-falsify` use Python with numpy and matplotlib;
  Fairbeam's managed runtime has both.

## Install

Claude Code, from this repository's plugin marketplace:

```bash
claude plugin marketplace add ismailakdag/fairbeam
```

```bash
claude plugin install fairbeam-research@fairbeam
```

To try a local checkout without installing, start Claude Code with
`claude --plugin-dir /path/to/fairbeam/agent-skills`.

Other assistants: copy the folders under `skills/` into the assistant's skills folder.

Without the skills, the MCP server's `reproduce_paper` prompt gives an assistant the same steps
in short form.

## Use

> Reproduce the antenna in this paper with Fairbeam: ~/papers/patch-2024.pdf. Compare S11 and gain.

The assistant asks for anything the paper leaves out, shows the design picture before running,
tells you how long the run is expected to take, and runs simulations one at a time.

## Credits

Adapted from [cst-paper-sim-skills](https://github.com/Neil2DP/cst-paper-sim-skills) by
Neil2DP (MIT). See [NOTICE.md](NOTICE.md).
