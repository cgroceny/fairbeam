# Releases and updates

Source stays in the public repository [ismailakdag/fairbeam](https://github.com/ismailakdag/fairbeam).
Release files go to a second public repository,
[ismailakdag/fairbeam-releases](https://github.com/ismailakdag/fairbeam-releases): the desktop
installers, the updater feed and the runtime components the app downloads, such as the macOS openEMS
pack. It holds release files and the issue tracker for app users, and no source.

## Updater

- The desktop app uses `tauri-plugin-updater`. After the viewer has loaded, it reads
  `https://github.com/ismailakdag/fairbeam-releases/releases/latest/download/latest.json` and, when
  a newer version exists, offers it in a native dialog (`src-tauri/src/updater.rs`). Installing stops
  the server and restarts the app. Debug builds and `FAIRBEAM_NO_UPDATE_CHECK=1` skip the check.
- The dialog appears only when there is an update; every check leaves a line in
  `<app data>/logs/shell.log` (skipped, up to date, offered and the answer, install failed, check
  failed with the error). See "Shell" in [DESKTOP.md](DESKTOP.md).
- Every updater artifact referenced by `latest.json` is signed with the Fairbeam updater key. The
  public key is in `src-tauri/tauri.conf.json` (`plugins.updater.pubkey`).
- The **private key** is `~/.tauri/fairbeam-updater.key` on the machine that builds the release.
  It was made once with `npx tauri signer generate -w ~/.tauri/fairbeam-updater.key`. It has no
  password, is outside the repository, and must never be committed, printed, logged or pasted
  anywhere. It goes only into the environment of the build shell. **Back it up**, for example in a
  password manager. Without it, the installed apps can no longer be updated.
- Windows installs updates in passive mode, with a small progress window and no questions.
- The dialog shows `latest.json`'s `notes`: a short plain-text summary (`publish-release.mjs
  --summary "..."`, else the notes' first paragraph without Markdown) and a link to the release page,
  which has the full notes. A native message box cannot scroll, so the app also strips Markdown and
  caps the text at 480 characters (`updater.rs` `dialog_notes`).

### Updates on macOS

- **Not in Applications:** macOS runs an app opened from Downloads or a disk image without moving
  it from a temporary, read-only copy (App Translocation). Such an app cannot replace itself.
  Before anything is downloaded, the app says so: "Move Fairbeam to Applications". The dialog
  names the user's own copy and offers Show in Finder.
- **Read-only volume:** a disk image or a read-only disk gets the same advice.
- **Another writable volume** (an external disk): `tauri-plugin-updater` moves the running app
  into the system temp folder, and that move fails across file systems ("Cross-device link (os
  error 18)"). The shell therefore installs the verified archive beside the app instead
  (`src-tauri/src/macos_update.rs`). It unpacks on the same volume and swaps the bundles
  atomically (`renamex_np` with `RENAME_SWAP`). It never deletes the only copy of the app.
- **After a failed install:** the startup check does not offer the same update again in that
  session.

## Publishing a version

Build only from a tag on `main` of the source repository (`git tag v<version>`), after the checks in
[CONTRIBUTING.md](../CONTRIBUTING.md) pass.

### Windows publisher signing

The Windows release currently has updater signatures, but no Authenticode publisher-signing
pipeline. This does not establish Smart App Control compatibility. A signing change must cover
the installer/application and the executable runtime dependencies that Windows loads, including
Python launchers and native `.pyd`/`.dll` files; signing only the installer cannot attest to those
other files.

Use a trusted code-signing provider or Microsoft's Artifact Signing service, as described in
[Microsoft's Smart App Control signing guidance](https://learn.microsoft.com/en-us/windows/apps/develop/smart-app-control/code-signing-for-smart-app-control).
Keep signing credentials outside the repository. Sign before final packaging and hashing;
changed runtime archives or wheels require reviewed pins/requirements and corresponding source
retention. Verify publisher signatures on the delivered files, then test installation, runtime
imports and application startup with Smart App Control enabled. Until those checks pass, retain
the [documented limitation](WINDOWS.md#smart-app-control-and-blocked-runtime-files). Tauri updater
signature verification remains a separate required release check.

### Build and publish

When example conversion changes, also run `python scripts/check-gallery-designs.py --out gallery-check.json`
with an openEMS/CSXCAD Python environment. This opt-in check copies every actual gallery selection
into a temporary workspace and verifies preview, editable Design creation and native geometry
admission. It runs no field propagation and does not establish numerical convergence. Keep the
receipt outside the checkout or remove the generated receipt before building the tagged release.

1. Bump the version in `package.json`, `src-tauri/tauri.conf.json`, `src-tauri/Cargo.toml` and
   `python/fairbeam/_meta.py` and `python/pyproject.toml`. The runtime refreshes its copy of the Python package when the bundled
   version changes.
2. Regenerate the third-party inventory with `npm run licenses`, review any changed licenses
   and exceptions in `scripts/licenses/exceptions.json`, and run `npm run check:licenses`.
   Commit `THIRD-PARTY-NOTICES.md` and `scripts/licenses/inventory.json` before tagging. The
   app bundles the notices, and `scripts/publish-release.mjs` attaches the same file as a release
   asset and includes it in `SHA256SUMS.txt`. Retain exact corresponding source archives and
   solver build inputs with the release; upstream links alone do not replace that retention.
3. Build each platform on its own machine with `npm run desktop:release` and the key in the
   environment. The release build adds `src-tauri/tauri.release.conf.json`
   (`createUpdaterArtifacts`), so it writes the updater artifact and its `.sig` next to the
   installer. `npm run desktop:build` stays a plain build that needs no key:

   ```bash
   # macOS (arm64)
   export TAURI_SIGNING_PRIVATE_KEY="$(cat ~/.tauri/fairbeam-updater.key)" TAURI_SIGNING_PRIVATE_KEY_PASSWORD=""
   npm run desktop:release
   #   -> bundle/macos/Fairbeam.app.tar.gz (+ .sig)   updater artifact
   #   -> bundle/dmg/Fairbeam_<v>_aarch64.dmg         manual download
   ```

   ```powershell
   # Windows (x64): the same key file, copied securely to %USERPROFILE%\.tauri\fairbeam-updater.key
   $env:TAURI_SIGNING_PRIVATE_KEY = Get-Content -Raw "$env:USERPROFILE\.tauri\fairbeam-updater.key"
   $env:TAURI_SIGNING_PRIVATE_KEY_PASSWORD = ""
   npm run desktop:release
   #   -> bundle/nsis/Fairbeam_<v>_x64-setup.exe (+ .sig)   installer and updater artifact
   ```

   On macOS the release is also signed with a Developer ID and notarized. The build reads the
   identity and an App Store Connect API key from the environment, never from the repository:

   ```bash
   export APPLE_SIGNING_IDENTITY="Developer ID Application: <name> (<team id>)"   # in the keychain
   export APPLE_API_KEY=<key id> APPLE_API_ISSUER=<issuer id>
   export APPLE_API_KEY_PATH=~/.appstoreconnect/private_keys/AuthKey_<key id>.p8  # chmod 600
   npm run desktop:release   # signs, notarizes and staples the .app
   xcrun notarytool submit bundle/dmg/Fairbeam_<v>_aarch64.dmg --key "$APPLE_API_KEY_PATH" \
     --key-id "$APPLE_API_KEY" --issuer "$APPLE_API_ISSUER" --wait
   xcrun stapler staple bundle/dmg/Fairbeam_<v>_aarch64.dmg
   spctl --assess --type execute -v bundle/macos/Fairbeam.app   # "source=Notarized Developer ID"
   ```

   Without the key, `desktop:release` stops once it has built the bundle. Everything is built,
   but no updater artifact is written. You can sign a file afterwards with
   `npx tauri signer sign -f ~/.tauri/fairbeam-updater.key -p "" <file>`.
4. Publish from each machine. The script creates or updates the `v<version>` release in
   `ismailakdag/fairbeam-releases`, uploads the files, and merges `latest.json` and
   `SHA256SUMS.txt`. Entries of platforms already published are kept. Publish with
   `--latest=false` first:

   ```bash
   node scripts/publish-release.mjs --version <version> --notes-file notes.md --latest=false \
     --asset darwin-aarch64=src-tauri/target/release/bundle/macos/Fairbeam.app.tar.gz \
     --file "src-tauri/target/release/bundle/dmg/Fairbeam_<version>_aarch64.dmg=fairbeam_<version>_macos-arm64.dmg"
   node scripts/publish-release.mjs --version <version> --latest=false \
     --asset windows-x86_64=src-tauri/target/release/bundle/nsis/Fairbeam_<version>_x64-setup.exe
   ```

   `--dry-run` shows what would be uploaded. The published files are named `fairbeam_<v>_...`.
   The updater looks at the release that is marked as the latest one. With `--latest=false` the
   release is created without that mark, so no installed app is offered it yet. Check the real
   assets first: download the DMG and the installer, open them, and check the update feed
   (`latest.json`, its signatures and `SHA256SUMS.txt`). Then mark the release:

   ```bash
   gh release edit v<version> -R ismailakdag/fairbeam-releases --latest
   ```

   The mark is a property of the release, so a later publish to the same version leaves it as it
   is. Never mark an older release as the latest again: the updater does not downgrade.
5. Once both platforms are verified and the release is promoted, update the website download
   links (`landing/index.html`, section `#download`: file names, sizes and minimum OS versions)
   through the repository workflow. Git-triggered website deployments are disabled. Publish one
   locally built, reviewed batch using the prebuilt workflow in [CI.md](CI.md).
6. Publish the matching source release in this repository, so that Zenodo archives the tagged
   source and gives the version a DOI. All versions also share one concept DOI.

   ```bash
   gh release create v<version> -R ismailakdag/fairbeam --verify-tag --title "Fairbeam <version>" \
     --notes "Installers and update files: https://github.com/ismailakdag/fairbeam-releases/releases/tag/v<version>"
   ```

   The archive is permanent, so create the source release only for the final tag. Zenodo takes
   the authors and the description from [CITATION.cff](../CITATION.cff) in the tagged commit, so
   update that file before tagging when the author list changes. The updater reads only
   `fairbeam-releases`, so source releases never reach installed apps.

### Linux AppImage publication

The Linux release target is **Ubuntu 24.04 LTS x86_64**, using
`src-tauri/tauri.linux.release.conf.json` and `npm run desktop:release:linux`. It produces a raw
Tauri 2 `.AppImage` with an adjacent `.AppImage.sig`; `linux-x86_64` is the updater platform key.
The unsigned `.deb` configuration remains a separate developer/package-manager route and does
not supply an AppImage updater artifact. Other Linux distributions are not qualified by the
Ubuntu baseline alone.

**Current readiness:** the updated native pack passed fresh Ubuntu 24.04.5 WSL runtime installation
through an owned loopback HTTP endpoint at source `05e544c2e0ec2d17afaed6777de7ae1501b45e5d`:
8.537 s, one complete native-archive GET and unchanged pinned hashes. The app-only refresh took
0.289 s without another archive GET. The Linux native-pack URL in `runtime/pins.json` remains
unpublished; this is not a public download test.

A local debug AppImage built from `c300ac0ca25186dc048a99525a70b3563527eede` in 70.208 s:
92,592,632 bytes, SHA-256
`6ed634beef3f753800dee7864eae44b45893131b1173532c1259fa0a24d76f8f`.
Inspection of its actual extracted SquashFS matched all 280 resources with zero mismatches,
including HF examples, `analytic.py` and the Linux installer. This build had updater artifacts
disabled; it supplies no signing, installed GUI or update result. Of its 165 regular ELF files,
163 matched 110 Debian packages; Fairbeam and `AppRun.wrapped` are the other two. Of those
110 packages, 83 lack exact package/version entries in the solver pack inventory. Inspection
of 41 typelibs and 37 schema files expanded the identified package manifest to 128 packages;
101 distinct license text files were retained in an evidence-only snapshot. The snapshot is
not integrated into the app. All 88 exact Debian source versions were subsequently retained
and 289 source files rehashed. AppRun, the GTK hook and outer runtime identities are established;
helper dependency sources/notices, generated-resource coverage and final rebundle verification
remain incomplete. These are publication blockers.
No public Linux AppImage is claimed. See
[LINUX.md](LINUX.md#updated-runtime-and-local-appimage-evidence) for the measured evidence and
limits; complete the remaining checks before advertising a Linux download.

1. Build and review the native pack using [the Linux pack workflow](LINUX.md#building-the-native-pack).
   Retain its `openems-pack.json`, `sources.json`, `NOTICE.md`, license texts, matching source
   archives and build inputs. The current Linux pack uses unmodified openEMS `12cd91de2`,
   CSXCAD `bd2c13339` and cp313 bindings; it does not include Windows/Mac native CPU patches.
   Publish the reviewed runtime archive and notices under a separate runtime tag with
   `--latest=false`. Download it independently and verify its SHA-256/size before treating the
   corresponding Linux pin as deliverable. Neither a local archive nor a loopback HTTP test
   verifies public delivery.
2. Merge the reviewed runtime/pin/configuration changes and version/notes through the normal PR
   process. Run the required source checks and retain their source provenance. Build the app
   only from the resulting clean `v<version>` tag on `main`, on the declared Linux baseline.
   Install that checkout's dependencies and supply the updater key only to the build environment:

   ```bash
   npm ci
   npm run check:linux-desktop
   npm run check:licenses
   export TAURI_SIGNING_PRIVATE_KEY="$(cat ~/.tauri/fairbeam-updater.key)"
   export TAURI_SIGNING_PRIVATE_KEY_PASSWORD=""
   npm run desktop:release:linux -- -- --locked
   unset TAURI_SIGNING_PRIVATE_KEY TAURI_SIGNING_PRIVATE_KEY_PASSWORD
   # Files are under src-tauri/target/release/bundle/appimage/.
   ```

   Do not echo the key or enable shell tracing. Record the actual AppImage filename, hash and
   build dependencies. Extract that artifact's SquashFS/AppDir, compare its runtime resources
   with the tagged source, and verify its `.sig` against the public updater key in the tagged
   configuration. Inventory the exact native desktop components in this AppDir, including
   GTK, WebKit and GStreamer; retain their versions, hashes, license/NOTICE texts and matching
   corresponding sources before publication. The separate managed solver pack inventory does
   not cover them. `npm run check:licenses` verifies the recorded inventory; a pass currently
   does not establish coverage of the AppImage's GTK/WebKit or other native desktop libraries.
   Complete and review that artifact-specific inventory rather than treating the license gate
   alone as publication clearance.
3. On a real Ubuntu desktop, test the AppImage from a writable location, fresh managed-runtime
   download, viewer startup, native file dialogs, a bounded CPU smoke and cancel/quit cleanup.
   Test repair, app-only runtime refresh and a signed update between actual AppImage versions;
   verify that the workspace survives. WSL headless imports and offline publisher tests do not
   establish these desktop/update results. Keep a manual version-to-version update separate
   from a check of the global Latest feed.
4. Once the artifact's native desktop notices/source retention and the desktop/update checks
   are complete, review the publisher plan and publish the qualified AppImage without promoting
   a new release:

   ```bash
   version="<version>"
   appimage="/absolute/path/to/the-built.AppImage"
   node scripts/publish-release.mjs --version "$version" --notes-file notes.md --latest=false \
     --asset "linux-x86_64=$appimage" --dry-run
   node scripts/publish-release.mjs --version "$version" --notes-file notes.md --latest=false \
     --asset "linux-x86_64=$appimage"
   ```

   The published artifact is `fairbeam_<version>_linux-x64.AppImage`, with its adjacent `.sig`.
   The publisher merges the `linux-x86_64` feed entry and checksums while retaining existing
   Windows/macOS entries. Re-download the published assets, compare bytes/checksums and verify
   the signature. Check the release's Latest status before and after publication: `--latest=false`
   prevents promotion of a new release; publishing to an existing release preserves its current
   status and can change that release's feed contents. Promotion and website download cards
   remain a separate maintainer step after all advertised platforms are verified.

## Issues and feedback

The public repository's issue tracker takes the reports of app users. The app's **Send feedback**
links open its issue forms; "Report a problem" fills in the version and the OS through query
parameters named by the form's field ids (`version`, `os`). The forms are kept here in
`release-repo/.github/ISSUE_TEMPLATE/` (`bug.yml`, `feature.yml`, and `config.yml` without blank
issues); copy that folder to the public repository's `.github/ISSUE_TEMPLATE/`. Keep the ids when
editing them, or the prefill stops working.

## Runtime components

- **Windows openEMS:** the pinned MSVC package includes the native CPU and time-domain HDF5
  batching patches. Its URL, SHA-256 and build provenance are recorded in `runtime/pins.json`;
  retain corresponding sources and notices with the runtime release.
- **macOS openEMS pack:** built with `scripts/build-openems-macos-pack.py` (docs/DESKTOP.md), then
  released under its own tag. The pack contains its license texts and `NOTICE.md`, and the NOTICE is
  also a separate asset. Create it with `--latest=false` so that it never becomes the latest
  release, which is where the updater feed lives:

  ```bash
  gh release create openems-macos-arm64-<version> <pack>.tar.gz NOTICE.md \
    -R ismailakdag/fairbeam-releases --latest=false --title "openEMS pack for macOS arm64 (...)" --notes-file notes.md
  ```

  Then pin its URL, SHA-256, size and `macos_min` in `runtime/pins.json`.

  The pack ships the native CPU patches ([CPU-OPTIMIZATION.md](CPU-OPTIMIZATION.md#macos-shipped-and-on-by-default)):
  `scripts/install-openems-macos.sh` applies them to openEMS `12cd91de2` (`NATIVE_CPU=0` skips them),
  the pack script records them in `openems-pack.json` and `NOTICE.md` and names the pack
  `...-ncpu1`. Check before publishing that the build printed `native CPU patches: yes`.

## Licensing of what is published

- openEMS is GPL-3.0-or-later; CSXCAD and fparser are LGPL-3.0-or-later. The macOS pack ships
  their license texts and a NOTICE that points to the exact source commits, together with a written
  offer of the complete corresponding source.
- Fairbeam declares GPL-3.0-or-later (`python/pyproject.toml`, `src-tauri/Cargo.toml`) and loads
  openEMS in the same process. Distributing the app therefore means offering Fairbeam's
  corresponding source to its recipients. The source of every version is the tag `v<version>` of the
  public source repository, and [NOTICE.md](../NOTICE.md) carries the written offer, which goes
  through the issues of the release repository. Tag the source before you publish its release.

## Changelog

One entry per release, newest first. The installers are on the
[release page](https://github.com/ismailakdag/fairbeam-releases/releases) of each version.

### 0.9.0, 2026-11-30

- Export and import Solids JSON packages (`fairbeam.solids/1`) with parameter and custom material
  deltas; expand or resize configuration dialogs and scale side panels and docks on QHD/4K screens;
  rotate the 3D camera in 90° quarter turns.
- Add folded dipole, quarter-wave ground-plane and 3-element Yagi starting drafts to the offline
  antenna calculator, plus `render_design` and `estimate_run` tools and version reporting in
  `fairbeam mcp`.
- Stream live intra-evaluation solver progress in the optimizer, plot saved FDTD field-energy decay
  in completed run Summaries, isolate failed sweep points so remaining runs finish, and recover an
  exited managed desktop run server in place.
- See the [full 0.9.0 release notes](release-notes/0.9.0.md).

### 0.8.6, 2026-11-07

- Pick the length and frequency units shown and typed (saved per design; Settings holds the
  default), with charts and readouts in the chosen unit; HF bands and HF dipole examples.
- Add `fairbeam mcp`, an MCP server for AI assistants, with its configuration in Settings.
- Add the offline antenna calculator, NEC2++ wire solves and models, free names for new designs,
  and fixes for Boolean labels, reusable settings, the energy chart and the MIMO table.
- See the [full 0.8.6 release notes](release-notes/0.8.6.md). The HF examples are not
  accuracy-qualified; the macOS previews 0.8.6-preview.1 to preview.4 led up to this release.

### 0.8.6-preview.4, 2026-11-07 (macOS preview, prerelease)

- Units per design (saved with it; Settings holds the default), charts and frequency readouts in the
  chosen unit, and an energy plot that no longer closes into a polygon during sweeps.
- HF example runs complete, but their numerical validation against an independent solver has not
  converged; the examples are not accuracy-qualified.
- See the [0.8.6-preview.4 notes](release-notes/0.8.6-preview.4.md).

### 0.8.6-preview.3, 2026-11-06 (macOS preview, prerelease)

- A second signed and notarized Apple silicon preview: pick the length and frequency units shown
  and typed, HF dipole examples at 7.1 and 14.2 MHz, and free file names for new designs. It is a
  prerelease and never becomes Latest.
- HF example runs complete, but their numerical validation against an independent solver has not
  converged; the examples are not accuracy-qualified.
- 0.8.6-preview.2 was built for an internal check and not published; unit labels and viewport
  readouts now follow the chosen units as well.
- See the [0.8.6-preview.3 notes](release-notes/0.8.6-preview.3.md).

### 0.8.6-preview.1, 2026-11-06 (macOS preview, prerelease)

- A signed and notarized Apple silicon preview for HF bands and canonical unit labels. It is a
  prerelease and never becomes Latest; installed apps are not offered it.
- HF example runs complete, but their numerical validation against an independent solver has not
  converged; the examples are not accuracy-qualified.
- See the [0.8.6-preview.1 notes](release-notes/0.8.6-preview.1.md) for the changes since 0.8.5
  and how to return to the stable release.

### 0.8.5, 2026-10-29

- Add qualified antenna/network analysis, sweep trends, band objectives, MIMO and array
  diagnostics, local mesh boxes, saved requirement masks and retained NF2FF postprocessing.
- Fix Windows managed Python installation under MSIX paths and allow system aliases above
  retained NF2FF roots on macOS, while rejecting links at or below the owned root.
- Update dependencies for the reported npm advisories and retain explicit limits on research
  PML and resonator qualification. Cylindrical PML PR #353 is excluded.
- See the [full 0.8.5 release notes](release-notes/0.8.5.md) for changes since v0.8.4,
  provenance and remaining limitations. 0.8.4 was released for Windows only.

- Include running and queued Blender renders in the desktop Quit and Close Window questions,
  with separate simulation/render counts. A final check catches work started while an unsaved-work
  question was open. Unavailable or unknown activity requires explicit consent; Cancel leaves
  the application and jobs running. This fixes [#314](https://github.com/ismailakdag/fairbeam/issues/314)
  in source after the published 0.8.4 tag; existing 0.8.4 downloads are unchanged.

### 0.8.4, 2026-10-23 (Windows only)

- Close and Quit ask before canceling running or queued simulations, including other models,
  sweeps, optimization and research runs. An unavailable run server also prompts. In 0.8.3,
  run cancellation was never mentioned, even when an unsaved-work question appeared.
  macOS Dock Quit and logout/restart requests now share the simulation, draft and pending-Save
  decisions. The first failed close-handler reply cancels the current decision; the next
  explicit request probes again. Update consent does not use the repeated-script-error exit fallback.
- Preserve design and result ownership across Save, Save As, model switches and failed previews.
  Missing-workspace recovery offers retry, the default workspace or another folder. A missing
  saved custom workspace is not silently recreated; the default workspace and missing
  subfolders can still be seeded. Damaged runtimes offer Repair.
- Keep native New/Open and Start/Design/Examples/Open Recent commands behind the active modal.
  Improve initial Simulation settings focus, retain Results with a minimized ribbon, and keep
  keyboard focus on Compare checkboxes across result refreshes. Update macOS menu conventions
  and application metadata.
- Use the singular run-warning form for one simulation, with English and Turkish coverage.
  Restore all five Windows/Linux native-menu hints: Save (Ctrl+S), Model tree (Ctrl+Shift+1),
  Results (Ctrl+Shift+2), Properties (Ctrl+Shift+3), and Minimize Ribbon (Ctrl+F1). The page
  retains shortcut handling on those platforms; macOS native accelerators are unchanged.
- Improve English and Turkish feedback for files, queues, exports and inputs. Reference-data
  drops belong to the visible Results/Examples comparison. Recognized macro drops (`.bas`,
  `.mcs`, macro-like `.txt`) and PCB drops (`.dxf`, `.gbr`, `.gerber`, `.drl`) point to their
  import tools; other unsupported types show an error. Measurement text is parsed before
  macro classification in Results.
- Show endpoint contact feedback and touching-primitive highlights. R/L/C elements distinguish
  contact, no contact and undetermined geometry; discrete ports show red rings only for no
  contact. These placement aids do not establish final mesh connectivity.
- Correct figure-export numbers, notes and dash patterns, preserving wrapped legends and raw
  names. Toolbar CSV downloads now include a UTF-8 BOM for headers such as Ω and ∠; package
  and clipboard data stay BOM-free. Scripts reading toolbar CSVs can use `utf-8-sig` to remove
  the BOM. Decimal values are preserved.
- Keep dimensions and reports consistent across mm, cm and m models. Preserve completed
  convergence outcomes when Stop races with completion, prevent the next density from starting
  after Stop, and keep integer sweep values consistent with preview.
- Reduce result-history transfers during list polling while retaining selected-result details.
  Preserve completed-run provenance during a long Save, and improve server ownership when
  startup requests overlap.
- Move optional GPU installation from startup to Settings, with progress and failure details.
  Runtime updates show step progress; bundled macOS runtime installation checks its minimum
  system version and offers an existing openEMS Python installation on older systems.
- Update English and Turkish workflow help, including the published Elmer guides. Add citation
  metadata and source-archive guidance, five opt-in research comparison fixtures, and more
  complete browser-failure diagnostics. These changes make no new solver-accuracy claims.

- Add experimental native microstrip and CPW ports with explicit mesh admission and no substitute
  feed on unsupported imports or exports. See [planar port limits](PLANAR-PORTS.md); software
  regression tests do not establish numerical accuracy or CPU/GPU equivalence.
- Show selectable R/L/C element symbols without changing circuit values, and keep file-drop
  feedback within the active import dialog, including VBA and PCB imports.
- Add research-fixture provenance and identity checks. These are opt-in research tools, not
  new measured validation of the solver.
The published 0.8.4 tag predates the Blender quit warning described under Unreleased. The
Windows bootstrap investigation [#251](https://github.com/ismailakdag/fairbeam/issues/251), the
macOS/Unix exit-during-spawn timing window and the native validation omissions remain documented
in the [historical review record](release-notes/0.8.4-draft.md). Elmer and coax remain experimental.

### 0.8.3, 2026-10-19

- Fix the desktop permission error when choosing to remove a portable `.fb` document and
  its results folder. The native archive command now has an app-manifest entry and viewer
  permission. In 0.8.2 the blocked action left files intact; list-only removal was unaffected.
- Add command-registration/manifest and capability checks to prevent missing native permissions.
- Ask before native window close or Quit discards unsaved Python editor text. Retain unapplied
  designer Python text across Start, design switches and reopening the panel within the session.
- Keep unapplied designer Python text attached to its document after first native Save or
  Save As. Switching Python models also checks unsaved editor text and waits for pending saves.
- Check unsaved work again after an update finishes downloading, before installation stops
  the app. Cancel or Later keeps drafts intact; edits made during download are included.
- Preserve decimal points while typing automatic mesh overrides in Simulation settings.
- Protect shared result folders even when sibling documents use different case or Unicode
  spellings for the same directory. Linked result folders remain protected.
- Skip malformed or unrelated result-index and workspace metadata files without blocking
  healthy projects. Failed index publication no longer prevents completed-run callbacks;
  concurrent index writers use separate temporary files and Windows file retries.
- Deliver rejected local API requests reliably when their body arrives after the headers.
  Isolate Windows bootstrap proxy tests with exclusive, OS-assigned ports.
- Removal remains recoverable through `Fairbeam Deleted`; this does not permanently erase files.

### 0.8.2, 2026-10-19

- Start shows five designs at a time, with Show more/Show less and search/filter support.
  Example copy actions are labelled and grouped with their own example.
- Optional project removal moves the portable `.fb` and its results folder together into
  `Fairbeam Deleted` for recovery. It does not permanently erase files or free disk space;
  local history and cached runs remain. Shared results, links and active runs stay protected.
- Removal handles AppleDouble metadata siblings and Unicode/case aliases on macOS;
  unreadable real sibling documents are identified in the error message.
- Forest and Academic appearance presets apply coordinated interface and viewport colors.
  Simulation settings are unchanged.
- The Windows first-use Open With limitation documented for 0.8.0 remains unchanged.
  Elmer and coax remain experimental; this release adds no solver accuracy claims.

### 0.8.1, 2026-10-18

- Fix new-design creation staying on Start after the initial native `.fb` save changes
  the workspace identity. Creation now enters Design after its own successful save;
  an unrelated document opened while saving still takes precedence.
- The Windows first-use Open With limitation documented for 0.8.0 remains unchanged.

### 0.8.0, 2026-10-18

- Portable `.fb` documents with native Open, Save and Save As, while keeping support for
  existing JSON designs. Saving a JSON design as `.fb` preserves the source JSON.
- Completed runs are saved automatically beside the document in separate `runs/*-v2`
  result directories, with checksummed packages. Unsaved design changes are not silently saved.
- macOS document saves preserve Finder extended attributes and ACLs; Unicode-normalized
  searches match decomposed file names and paths.
- Updated Windows CPU runtime and Windows-only HDF5 time-domain batching. macOS keeps its
  existing CPU runtime and GPU behavior. Elmer and coax remain experimental; this release
  does not establish convergence or accuracy for arbitrary designs.
- **Known Windows limitation:** on some installations Fairbeam may not appear in the initial
  Open With picker. Choose **Open With > Choose another app > Choose an app on your PC** and
  select `%LOCALAPPDATA%\Fairbeam\fairbeam.exe`, then choose **Always**. Cold double-click,
  Open With and delivery to an already running app were verified after this explicit choice;
  automatic first-install discovery remains unresolved. Opening `.fb` from within Fairbeam
  is also available.

### 0.7.8, 2026-10-17

- **Simulation reliability:** serialize claims on simulation directories so competing CLI processes cannot overwrite a live run. Process captured stdout/stderr before finalizing results, preserving delayed final bundle messages and reporting incomplete capture.
- **Runtime maintenance:** after a successful verified install or refresh, remove obsolete download archives and orphan partial files. Preserve the pinned engine and uv archives for repair; keep CPU/GPU caches separate and skip linked paths. Cleanup failures do not fail an otherwise successful installation.
- **Research and documentation:** add the opt-in thin-PEC coupled-stripline test fixture and its bounded lossless/constant-conductivity comparison record. Fix rejected-cohort status reporting and the Turkish validation link. The fixture is not a gallery model or a new solver capability; finite copper and general antenna convergence remain outside its scope.

### 0.7.7, 2026-10-17

- **Geometry and mesh:** fix extrusion axes after composed rotations; include dispersive geometry and whole-band pole bounds in automatic dielectric meshing. Materials without a safe automatic bound require an explicit validated mesh.
- **Numerical results:** use the full incident-wave basis for embedded element patterns, canonical matrix reflection for S11 consumers, and a singular-value passivity check. Incomplete data no longer produce a definite passivity result.
- **Optimization:** native candidates require established energy convergence for every driven port. Missing or nonfinite goal metrics cannot become a successful or best candidate.
- **Editor and display:** keep delayed source/history responses attached to their document, convert field-plane display/export coordinates to mm, and stop presenting unavailable realized gain as a valid quantity.
- **Existing results:** rerun models affected by composed extrusion or dispersive automatic meshing; re-evaluate old optimizer winners and regenerate matched-basis element patterns where needed. See [the review follow-up](REVIEW-2026-10-17.md) for reproductions and limits. These checks do not establish general antenna accuracy or mesh convergence.

### 0.7.6, 2026-10-15

- **Editable examples:** convert tilted cylinders and tubes, native coaxial ports and ideal curve wires into Design without replacing their geometry. The helix example can now open as an editable design; ideal wires retain zero radius. Conversion still reports parameters whose expressions cannot be preserved.
- **Geometry export:** ideal zero-radius wires have no solid surface, so STL, GLB and Blender solid exports now explain that limitation instead of exporting their display-only thickness as physical geometry.
- **Design appearance:** save material/part opacity and the opening camera view. Coaxial display metadata survives native previews and Python round trips. Overlapping port labels are stacked, including dense arrays.
- **Larger designs:** preview and save design documents up to 32 MiB; Python source and unrelated request limits remain unchanged. Manual coaxial mesh checks require axial endpoints, without incorrectly requiring a transverse centerline mesh line.
- **Coaxial workflow:** Python model conversion, native time-axis evaluation and compatible waveguide-port macro export include the fixes merged since 0.7.5. CPU-only support and curved-conductor mesh qualification warnings remain.
- **Runtime and setup:** macOS upgrades remove the obsolete runtime libs distribution and use the renamed r2 pack. Missing-Elmer guidance points to its setup controls; openEMS remains the default and Elmer is not installed automatically.
- **Known limits:** Elmer patch S11/mesh qualification, general periodic/Floquet support and curved-PEC coaxial accuracy remain research work. This release does not establish new solver accuracy or convergence claims.

### 0.7.5, 2026-10-11

- **Optional experimental Elmer workflows:** bounded cavity and single-port patch runs from Design Run. Driven results use the ordinary Results tree, S11, impedance, Smith and directivity views. Elmer must be installed separately; openEMS remains the default and its simulation path is unchanged.
- **Known limitation:** Elmer patch S11 does not yet agree with the openEMS comparison, mesh convergence has not been established, and FEM runs can be slow. This is a research/development option, not a validated general antenna solver. Directivity is not gain or efficiency. See [RESEARCH-SOLVERS.md](RESEARCH-SOLVERS.md).
- **Design materials:** select built-in and user-library materials directly while creating a shape; the selected material is added to the design.
- **FEM setup and results:** explicit finite-feed/PEC approximation preserves the original design, stale-server guidance, adjustable substrate layers, consistent complex-phase convention and persistent results.

### 0.7.4, 2026-10-11

- Include the standalone Elmer adapter in desktop resources and managed runtime updates, fixing capability checks in installed apps. A staged-package regression verifies imports without the source checkout.
- Explain the fixed Elmer cavity workflow and the separate experimental periodic CPU build requirement in English and Turkish, with setup instructions in the panel.
- Align the folded Mesh menu as a readable vertical action list.

### 0.7.3, 2026-10-11

- **Experimental coaxial TEM ports (CPU):** editable native openEMS ports, material references, generated geometry, saved projects and Python export. Mesh/probe/PML guards reject invalid setups. The editor and Checks warn that curved-conductor meshing can shift phase and impedance and require refinement checks. Same-model parity was verified on a synthetic air line; general accuracy and GPU support are not claimed. See [COAXIAL-PORTS.md](COAXIAL-PORTS.md).
- **Simulation quality:** feed/mesh and convergence checks improved; the unconverged Blade gallery example was removed. Existing results still require independent verification.
- **Results and projects:** fixes for stale result selection, physical port mapping, reference sweeps, Smith/Touchstone references and local viewer file identity. Compare and array controls fit narrow result panes more reliably.
- **Documentation and delivery:** privacy documentation aligned with optional install counts; validation limits retained; redundant hosted CI and automatic website deployments reduced.

### 0.7.2, 2026-10-07

- **Install counts (optional):** on first start Fairbeam asks whether it may count installs. If you allow it, it sends at most once a week a random install ID (created on your computer, not derived from it), the app version, the operating system and the CPU architecture; nothing about your designs, files or results. You can turn it off or reset the ID in Settings at any time. The server keeps only weekly totals. See the [privacy page](https://fairbeam.org/privacy.html) and [TELEMETRY.md](TELEMETRY.md).

### 0.7.1, 2026-10-07

- **VBA macro import:** degree trig functions (sind, cosd, tand, atnd and inverses), ThickenSheetAdvanced and Loft between two planar profiles; unsupported items are reported by name instead of being dropped. A tetrahedral or surface mesh setting no longer sets the FDTD density.
- **Mesh:** new setting Refine fine features (Simulation settings › Mesh, `mesh.refine_features`) refines the automatic mesh locally across narrow gaps, notches, feed gaps and slanted thin strips. It is off by default for every design, because it adds cells and can shift the input impedance of wire antennas; the Checks list suggests it when fine features are under-resolved. The UAV blade example turns it on. See [MESHING.md](MESHING.md).
- **Results:** a Figure menu exports the current plot as PNG or SVG; figure, CSV and Touchstone files share one naming scheme. Matched bands show their Center (band middle) and Best match (|S11| minimum) separately, also in the Summary, the reports and the CSV exports (`f_center_GHz` now means the band middle, `f_best_GHz` the minimum; the sweep CSV has `band_center_ghz` and `band_best_ghz`).
- **Simulation:** mesh mode names agree between Settings and the Run dialog, the threads setting reaches the Run dialog, and the live run panel no longer reports the excitation as still running on short runs.
- **Interface and docs:** Turkish texts reviewed, Turkish documentation, third-party license notices in the app (About).


### 0.7.0 — first release of Fairbeam, 2026-10-06

Fairbeam is a desktop app for macOS (Apple silicon) and Windows x64 that designs, simulates and
documents antennas on the open-source openEMS FDTD solver. It installs its own runtime on first
start and needs no admin rights.

- **Designer.** A ribbon-based 3D designer: parametric solids and sheets, Boolean operations,
  ports and lumped elements, materials and an automatic mesh, with checks that explain what to fix.
  English and Turkish interface.
- **Simulation.** Runs on the CPU or, when the GPU runtime is installed, on the GPU
  engine. Parameter sweeps, an optimizer, mesh convergence studies, multi-port structures and
  arrays, and dispersive materials.
- **Results.** S-parameters, impedance, matched bands, far field (directivity, gain, realized gain,
  efficiency), E and H field planes, summary tables and run comparison overlays.
- **Python models.** Models written as small Python files, run from the app or with the `fairbeam`
  command. The run server and the Run panel start from the same files.
- **Files and export.** Self-describing project bundles, Touchstone, CSV, STL, glTF, Blender
  scenes (rendered images require Blender), preview Gerber and Excellon fabrication output
  requiring independent review, and PCB artwork import for the documented file subsets.
- **Coming from the previous app.** Fairbeam is a separate app. On its first start it can import your
  settings, workspace and Python models and then help remove the old app; files the old app wrote
  still open ([MIGRATING-FROM-ANTENLAB.md](MIGRATING-FROM-ANTENLAB.md)).
- **Updates.** By default, the app checks GitHub for updates on startup and offers installation with
  progress for download, installation and restart. Startup checks can be disabled.
- Optional sign-in ([ACCOUNTS.md](ACCOUNTS.md)) and pseudonymous usage counts
  ([TELEMETRY.md](TELEMETRY.md)) are built but switched off in this release.
