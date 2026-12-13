# Fairbeam documentation

**New to Fairbeam? Start with [Getting started](GETTING-STARTED.md)**: install the desktop app and
design, run and read a patch antenna. The repository [README](../README.md) is the
short overview. To contribute, read [CONTRIBUTING.md](../CONTRIBUTING.md) and the
[AI policy](../AI_POLICY.md).

The user guides and the reference are also published at https://fairbeam.org/docs/ (the list is
`landing/docs.json`; the pages are built from these files). Turkish editions are published at
https://fairbeam.org/docs/tr/ from `docs/tr/<source basename>.md`, including sources outside
`docs/`. Keep the heading order and levels, code blocks, commands and numeric values in step with
the English source. Relative links use the English source location; the site preserves its heading
IDs so links and language switching keep the same section. Page and group titles use `titleTr` in
`landing/docs.json`; shared site strings remain in `landing/language.js`.

Run `npm run check:docs-translations` and `npm run check:links` after editing translations. The
build also rejects changed code examples or heading structure. Missing translations render the
English body with a Turkish note; the completeness check requires every published page to be
translated. To check a locally served site in Chrome, run `npm run check:docs-language` with
`FAIRBEAM_DOCS_URL` pointing to it; `FAIRBEAM_SCREENSHOT_DIR` optionally saves the screenshots.
See [focused check prerequisites](CHECKS.md) for Node checks, isolated browser checks and
the separately opted-in Elmer integration.

## Using Fairbeam

| Guide | What it covers |
| --- | --- |
| [Getting started](GETTING-STARTED.md) | Installing the desktop app (macOS signed with a Developer ID and notarized by Apple, Windows), a walkthrough from the patch starter to results, the other starters, mesh convergence, field planes, sweeps and the optimizer, importing a VBA macro, where files live, reporting a problem |
| [Antenna starting dimensions](ANTENNA-CALCULATOR.md) | Offline classical antenna starting estimates (dipole, folded dipole, monopole, radial ground-plane, 3-element Yagi-Uda, patch), editable 3D drafts, assumptions and JSON export |
| [Transmission-line starting dimensions](TRANSMISSION-LINES.md) | Analysis and width/length synthesis for microstrip, centered stripline, CPW, grounded CPW and a bounded slotline model |
| [Running from source](FROM-SOURCE.md) | Requirements, building openEMS and installing Fairbeam from the repository, first run, the test suite, platform notes |
| [The designer](DESIGNER.md) | The visual workspace: start screen and starters, the one-row ribbon (Home, Modeling, Transform, View, Simulation, Optimize, Post-processing), navigation tree and components, modeling, checks, simulation settings, mesh view and mesh convergence, running and results (efficiency, gain patterns, field planes), project files, views and renders, VBA macro import, known limitations and feedback |
| [Example designs](../examples/designs/README.md) | Five 867 MHz antennas as designer files (wideband, meander and sleeve dipoles, collinear, Yagi), with parameters, results and how to scale them |
| [CLI reference](CLI.md) | Every `fairbeam` command and the options of `run` |
| [External Elmer experiment](ELMER-EXPERIMENT.md) | Opt-in native PEC cavity research benchmark |
| [Dielectric cavity qualification](FEM-QUALIFICATION.md) | Opt-in native Elmer material-mapping, eigenfrequency scaling and refinement controls |
| [Experimental solvers](EXPERIMENTAL-SOLVERS.md) | Installed-app Elmer setup, supported geometry and numerical limitations |
| [Experimental coaxial TEM ports](COAXIAL-PORTS.md) | CPU port contract and retained qualification limits |
| [Solver research notes](RESEARCH-SOLVERS.md) | Bounded periodic unit-cell and Elmer experiments, evidence and development checks |
| [Research preparation](RESEARCH-PREPARATION.md) | Floquet channel plans and bounded Design-to-Elmer mesh export; no solver execution |
| [Writing models](MODELS.md) | Model files (`MODEL`, `PARAMS`, `build`), an example, templates and the in-app editor |
| [Automatic meshing](MESHING.md) | `sim.auto_mesh()`: options, rules, report, validation against hand meshes |
| [Native planar ports](PLANAR-PORTS.md) | Experimental microstrip/CPW feeds, final-grid probes, physical termination, real references and bounded validation controls |
| [Run server and Run panel](RUN-SERVER.md) | `fairbeam serve`, the Run panel, sweeps, comparison overlays, the optimizer in the UI |
| [Optimizer](OPTIMIZE.md) | Goals, driven ports, algorithms, output and simulated examples |
| [NEC thin-wire solver](NEC.md) | Explicit PEC wire export, optional NEC2++ execution and dipole matching optimization |
| [Studies](STUDIES.md) | `sweep`, `converge`, `touchstone` and the study file format |
| [Multi-port structures and arrays](MULTIPORT.md) | One run per driven port, S-matrices, the S-parameters and Array tabs |
| [Arrays](ARRAYS.md) | Embedded element patterns, normalization, beam steering, the 2Ã—1 and 4Ã—1 arrays |
| [Drawings, figures, package, fabrication](EXPORTS.md) | Technical drawings, publication figures, the export package, the PDF report, Gerber/Excellon/DXF |
| [GPU engine](GPU.md) | The optional GPU build of openEMS (Metal on Apple silicon, CUDA on Windows) and measured timings |
| [Paired CPW feed](../scripts/native-cpw/README.md) | Experimental Windows CUDA source patch and Python setup for an exterior coplanar launch |
| [Desktop app](DESKTOP.md) | The Tauri app: managed runtime (uv, CPython, openEMS), workspace, shell, packaging |
| [Releases and updates](RELEASES.md) | Public release repository, updater key, publishing installers (macOS signing and notarization) and the macOS openEMS pack, what each version added |
| [Fairbeam on Windows](WINDOWS.md) | Running simulations locally on Windows 10/11: openEMS, the Python package, the run server and the viewer |

## Background and reference

| Document | What it covers |
| --- | --- |
| [How results are computed](RESULTS.md) | Excitation, end criterion, S11/Zin, bands, far field, efficiency, gain; accuracy notes |
| [Retained far-field postprocessing](NF2FF-POSTPROCESS.md) | Additional frequencies from owned raw recordings, immutable provenance, CLI and run-server API |
| [Validation](VALIDATION.md) | Comparison with closed-form theory; mesh convergence; recommended settings |
| [Experimental periodic CPU study](../scripts/experimental-periodic/README.md) | Opt-in native source patch and reproducible zero-phase unit-cell research gates; not production Floquet support |
| [Lumped resistor in openEMS](openems-lumped-resistor.md) | How the lumped resistor behaves, and why the Wilkinson residual is not a resistor error |
| [Bundle schema](BUNDLE.md) | `fairbeam.project/1`, field by field |
| [Project files (.fb)](FB-DOCUMENT.md) | Save/Open, adjacent results, move/share and recovery |
| [Project storage implementation](FB-DOCUMENT-DEVELOPMENT.md) | Storage contracts, metadata policy and platform regression checks |
| [Architecture](ARCHITECTURE.md) | Data flow, run server, project layout, roadmap |
| [Design](DESIGN.md) | Visual design rules, tokens, layout primitives, keyboard map |
| [Turkish UI glossary](i18n-glossary.md) | The Turkish/English terms of the interface and the alternatives considered for each term |
| [Usage statistics](TELEMETRY.md) | Opt-in weekly install counts, download totals and the privacy notice. Asked once on first start in release builds |
| [Optional sign-in](ACCOUNTS.md) | GitHub and Google sign-in for the desktop app: the build switches, the flow, what is stored. Built but switched off |
| [Deploy](DEPLOY.md) | The public site (landing page and demo) on Vercel |
| [CI and website publishing](CI.md) | Required checks, safe reuse after merge and one website deployment per reviewed batch |
| [Benchmarks](BENCHMARKS.md) | The historical benchmark set of 14 examples on reference machines (Windows and macOS): results and solver times |
| [Designer state and viewport checks](DESIGNER-STATE-LIFECYCLE.md) | The designer async-state tests and the viewport lifecycle checks, and how to run them |
