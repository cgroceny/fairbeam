// Start screen: a new project (blank, or from a template), your designs, your Python models and
// the examples (opened in Examples mode, #51). Designing needs the local run server; the examples
// open without it. A design's own runs are not listed here: they open under the design.
// The footer links to the public issue tracker (FeedbackLink).
import { createEffect, createMemo, createSignal, For, on, onMount, Show } from "solid-js";
import { Box, CircuitBoard, CopyPlus, FilePlus2, FileCode, FileUp, FolderOpen, LoaderCircle, MessageSquare, PenTool, Pencil, Play, Plus, Search, Star, Trash2 } from "lucide-solid";
import { ApiError } from "../runner/api";
import { models, openRunPanel, openExampleCopy, probeServer, refreshModels, serverState } from "../runner/store";
import { isDesktopShell } from "../lib/telemetry";
import { confirmReplaceDraft, createDesign, deleteDesign, dirty, enterDesign, file, openNativeDocument } from "../designer/store";
import { openUserProject } from "../runner/openProject";
import { index } from "../state";
import { exampleGroups } from "../lib/examplePicker";
import { exampleEntries, exampleSourceFor } from "../runner/examples";
import { setAppMode } from "../workspace";
import { dialog, file as editorFile, setDialog, setNewModelKind, setPanelTab } from "../editor/store";
import NewModelDialog from "../editor/NewModelDialog";
import { pythonHint, runnablePythonModels, runPythonModel, setPythonHint } from "../runner/startPython";
import { DEMO } from "../env";
import FeedbackLink from "../components/FeedbackLink";
import { setCstImportOpen } from "../lib/cstImport";
import { setPcbImportOpen } from "../lib/pcbImport";
import { designFileHint, designIdError, freeDesignId } from "../lib/designId";
import { TEMPLATE_GROUPS, type TemplateKey } from "../designer/templates";
import { openPythonModelAsDesign } from "../designer/pythonModel";
import { locale, t } from "../i18n";
import { createDesignActions } from "./DesignActions";
import { hasUndatedProjects, projectLocation, visibleProjects, type ProjectSort } from "./projectList";
import AntennaCalculator from './AntennaCalculator';
import TransmissionLineCalculator from './TransmissionLineCalculator';

const focusAfterRender = (id: string) => requestAnimationFrame(() => {
  document.getElementById(id)?.focus();
});

// a translated sentence with a marked-up part: the text around {command} / {name} stays plain
const withCommand = (text: string, command: string) => {
  const [before, after = ""] = text.split("{command}");
  return <>{before}<span class="mono">{command}</span>{after}</>;
};
const withName = (text: string, name: string) => {
  const [before, after = ""] = text.split("{name}");
  return <>{before}<b>{name}</b>{after}</>;
};

function storedFavorites(): Set<string> {
  try {
    const parsed = JSON.parse(localStorage.getItem("fairbeam.home.favoriteDesigns") ?? "[]");
    return new Set(Array.isArray(parsed) ? parsed.filter((key): key is string => typeof key === "string") : []);
  } catch { return new Set(); }
}
function storedSort(): ProjectSort {
  try { return localStorage.getItem("fairbeam.home.designSort") === "name" ? "name" : "modified"; }
  catch { return "modified"; }
}
function storedFavoritesOnly(): boolean {
  try { return localStorage.getItem("fairbeam.home.favoritesOnly") === "true"; }
  catch { return false; }
}
function persistHome(key: string, value: string) {
  try { localStorage.setItem(key, value); } catch { /* storage may be unavailable */ }
}

export default function Home() {
  const examples = createMemo(() => exampleEntries(index()));
  // the header picker's groups and detail lines (frequency, cells), from the same helper
  const exampleList = createMemo(() => exampleGroups(examples(), (c) => t(`examples.group.${c}`)));
  const [name, setName] = createSignal("");
  const [template, setTemplate] = createSignal<TemplateKey>("empty");
  const [busy, setBusy] = createSignal(false);
  const [error, setError] = createSignal("");
  const [designQuery, setDesignQuery] = createSignal("");
  const [designSort, setDesignSort] = createSignal<ProjectSort>(storedSort());
  const [favoriteKeys, setFavoriteKeys] = createSignal<Set<string>>(storedFavorites());
  const [favoritesOnly, setFavoritesOnly] = createSignal(storedFavoritesOnly());
  const online = () => serverState() === "online";
  // The name field starts filled in from the chosen starter ("Half-wave dipole", or "… 2" when a
  // design has that name), and follows the starter, and the interface language, until the user
  // types a name of their own. The file name is its ASCII form, with a suffix when that is a
  // bundled example's id (freeDesignId: "Patch antenna" is saved as patch_antenna_2).
  const [autoName, setAutoName] = createSignal("");
  const modelKeys = () => models().map((m) => m.key);
  const starterName = (key: TemplateKey) => {
    const tpl = TEMPLATE_GROUPS.flatMap((g) => g.templates).find((x) => x.key === key);
    const base = tpl ? t(tpl.name) : "";
    let n = base, k = 2;
    while (base && models().some((m) => m.key === freeDesignId(n, modelKeys()).id) && k < 100) n = `${base} ${k++}`;
    return n;
  };
  // models too: the list loads after the server is online, and the name must then skip the taken ones
  createEffect(on([template, online, locale, models], () => {
    if (!online() || (name().trim() && name() !== autoName())) return;
    const n = starterName(template());
    setAutoName(n);
    setName(n);
  }));
  const id = () => freeDesignId(name(), modelKeys()).id;
  const idError = () => (!name().trim() ? "" : designIdError(id(), modelKeys()));
  // designs that do not load stay listed (greyed, with the reason) rather than vanishing: a file
  // made by a newer Fairbeam, or a hand edit, would otherwise look lost. A failed entry has no kind.
  // The bundled example designs (read-only) are not the user's: they are only the sources of
  // "Open as new design…" for their examples.
  const designs = createMemo(() => models().filter((m) => !m.readonly && (m.error ? m.file?.endsWith(".design.json") : m.kind === "design")));
  const designActions = createDesignActions(designs);
  const shownDesigns = createMemo(() => visibleProjects(designs(), designQuery(), designSort(), favoritesOnly(), favoriteKeys()));
  const [designLimit, setDesignLimit] = createSignal(5);
  createEffect(on([designQuery, designSort, favoritesOnly], () => setDesignLimit(5)));
  const displayedDesigns = createMemo(() => shownDesigns().slice(0, designLimit()));
  const showUnknownModifiedNote = () => designSort() === "modified" && hasUndatedProjects(designs());
  const toggleFavorite = (key: string, button: HTMLButtonElement) => {
    const removingFocusedRow = favoritesOnly() && favoriteKeys().has(key) && document.activeElement === button;
    const rows = displayedDesigns();
    const position = rows.findIndex((entry) => entry.key === key);
    const neighbor = rows[position + 1] ?? rows[position - 1];
    const next = new Set(favoriteKeys());
    if (next.has(key)) next.delete(key); else next.add(key);
    setFavoriteKeys(next);
    persistHome("fairbeam.home.favoriteDesigns", JSON.stringify([...next]));
    if (removingFocusedRow) requestAnimationFrame(() => {
      // The removed row leaves focus on body. Keep keyboard users at the next row, or at
      // the filter that can reveal their designs again; don't override a subsequent click.
      if (document.activeElement !== document.body) return;
      document.getElementById(neighbor ? `home-favorite-${neighbor.key}` : "home-favorites-only")?.focus();
    });
  };
  const loadError = (e: string) => {
    const msg = e.split("\n")[0].replace(/^DesignError:\s*/, "").slice(0, 160);
    return /not valid JSON/i.test(msg)
      ? t("home.designs.damaged", { error: msg })
      : t("home.designs.loadError", { error: msg });
  };
  // deleting a design: the row asks first; the server moves the file into its history folder
  const [confirming, setConfirming] = createSignal<string | null>(null);
  const [deleting, setDeleting] = createSignal(false);
  const [removeFiles, setRemoveFiles] = createSignal(false);
  const [delNote, setDelNote] = createSignal<{ tone: "good" | "bad"; text: string } | null>(null);
  const remove = async (key: string, fileName: string) => {
    setDeleting(true);
    setDelNote(null);
    try {
      const entry = designs().find(m => m.key === key);
      const project = removeFiles() && isDesktopShell() && entry?.document?.results_directory
        ? { path: entry.document.path, results_directory: entry.document.results_directory } : undefined;
      const recovery = await deleteDesign(key, project);
      setDelNote({ tone: "good", text: project ? t("home.designs.archived", { path: recovery }) : t("home.designs.deleted", { file: fileName }) });
    } catch (err) {
      const a = err as ApiError;
      setDelNote({ tone: "bad", text: a.status === 0 ? t("home.serverUnreachable") : a.message || String((err as { error?: string }).error ?? err) });
    } finally {
      setDeleting(false);
      setConfirming(null);
      focusAfterRender("home-delete-note");
    }
  };
  const pythonModels = createMemo(runnablePythonModels);

  onMount(() => {
    if (!DEMO && online()) refreshModels();
  });

  const create = async (e: Event) => {
    e.preventDefault();
    if (!name().trim() || idError() || busy()) return;
    // an unsaved open design is saved or given up first; Cancel creates nothing
    if (!(await confirmReplaceDraft("create", name().trim()))) return;
    setBusy(true);
    setError("");
    try {
      await createDesign({ id: id(), name: name().trim(), template: template() });
    } catch (err) {
      const a = err as ApiError;
      setError(a.status === 0 ? t("home.serverUnreachable") : a.message);
      focusAfterRender("home-create-error");
    } finally {
      setBusy(false);
    }
  };

  const runModel = runPythonModel;
  // A new Python model starts in the code editor. Once saved, convert it to a Design and open the
  // Design Python panel so the source remains editable alongside its geometry.
  const [creatingModel, setCreatingModel] = createSignal<string | undefined>(undefined);
  const [pythonDesignBusy, setPythonDesignBusy] = createSignal(false);
  const newPythonModel = () => {
    if (pythonDesignBusy()) return;
    setCreatingModel(editorFile()?.id ?? "");
    setPythonConversionError(null);
    setPythonHint(false);
    setNewModelKind("python");
    setDialog("new");
  };
  const [pythonConversionError, setPythonConversionError] = createSignal<{ id: string; message: string } | null>(null);
  const openPythonAsDesign = async (sourceId: string) => {
    if (pythonDesignBusy()) return;
    setPythonConversionError(null);
    setPythonDesignBusy(true);
    try {
      await openPythonModelAsDesign(sourceId);
    } catch (err) {
      const a = err as ApiError;
      await refreshModels();
      setPythonConversionError({ id: sourceId, message: a.status === 0 ? t("home.serverUnreachable") : a.message });
    } finally {
      setPythonDesignBusy(false);
    }
  };
  const openPythonCode = async () => {
    const key = pythonConversionError()?.id;
    if (!key) return;
    setPythonConversionError(null);
    setAppMode("results");
    setPanelTab("code");
    await openRunPanel(key);
    setPanelTab("code");
  };
  createEffect(on(dialog, (d) => {
    const before = creatingModel();
    if (d !== null || before === undefined) return;
    setCreatingModel(undefined);
    setNewModelKind("design");
    const f = editorFile();
    if (f && f.id !== before && !f.readonly) {
      if (models().some((m) => m.key === f.id && m.kind !== "design")) void openPythonAsDesign(f.id);
      else { setAppMode("results"); void openRunPanel(f.id); }
    }
  }));

  return (
    <main class="home">
      <div class="home-inner">
        <header class="home-head">
          <h1>{t("home.title")}</h1>
          <p class="muted">{t("home.subtitle")}</p>
        </header>
        <Show when={!DEMO}><p class="home-quickstart">{t("home.quickStart")}</p></Show>
        <AntennaCalculator />
        <TransmissionLineCalculator />

        <Show when={!DEMO} fallback={<p class="note">{t("home.demoNote")}</p>}>
          <Show when={online()} fallback={
            <section class="home-card home-offline">
              <Show when={serverState() === "checking" || serverState() === "unknown"} fallback={
                <>
                  <h2>{t("home.offline.title")}</h2>
                  <p><Show when={isDesktopShell()} fallback={withCommand(t("home.offline.body"), "fairbeam serve")}>{t("home.offline.desktop")}</Show></p>
                  <button class="btn btn-ghost btn-sm" onClick={() => probeServer()}>{t("home.offline.checkAgain")}</button>
                </>
              }>
                <p class="muted"><LoaderCircle size={14} class="rs-spin" aria-hidden="true" /> {t("home.offline.looking")}</p>
              </Show>
            </section>
          }>
            <div class="home-grid">
              <section class="home-card">
                <h2><FilePlus2 size={16} aria-hidden="true" /> {t("home.newProject.title")}</h2>
                <form class="stack" onSubmit={create}>
                  <label class="field">
                    <span>{t("home.newProject.name")}</span>
                    <input autocomplete="off" class="field-text" type="text" maxLength={80} value={name()} placeholder={t("home.newProject.placeholder")} aria-invalid={!!idError()}
                      aria-describedby={error() ? "home-name-hint home-create-error" : "home-name-hint"}
                      onInput={(e) => { setName(e.currentTarget.value); setError(""); }} />
                    <span id="home-name-hint" class={idError() ? "rp-error nm-hint" : "rp-hint nm-hint"} aria-live="polite">{idError() || (name().trim() ? designFileHint(name(), modelKeys()) : t("home.newProject.fileHint"))}</span>
                  </label>
                  <div class="home-templates" role="radiogroup" aria-label={t("home.newProject.startFrom")}>
                    <For each={TEMPLATE_GROUPS}>{(g, i) => (
                      <div class="home-tpl-group" role={g.label ? "group" : undefined} aria-labelledby={g.label ? `home-tpl-group-${i()}` : undefined}>
                        <Show when={g.label}><span id={`home-tpl-group-${i()}`} class="home-tpl-label">{t(g.label)}</span></Show>
                        <div class="nm-list home-tpl-list">
                          <For each={g.templates}>{(tpl) => (
                            <label class="nm-option" classList={{ selected: template() === tpl.key }}>
                              <input type="radio" name="home-template" value={tpl.key} checked={template() === tpl.key} onChange={() => setTemplate(tpl.key)} />
                              <span class="nm-option-text">
                                <span class="nm-option-name">{t(tpl.name)}</span>
                                <span class="nm-option-sub">{t(tpl.sub)}</span>
                              </span>
                            </label>
                          )}</For>
                        </div>
                      </div>
                    )}</For>
                  </div>
                  <Show when={error()}><p id="home-create-error" class="rp-error" role="alert" tabIndex={-1}>{error()}</p></Show>
                  <button class="btn btn-primary" type="submit" disabled={!name().trim() || !!idError() || busy()}
                    title={!name().trim() ? t("home.newProject.needName") : idError() || undefined}>
                    <PenTool size={14} aria-hidden="true" /> {busy() ? t("home.newProject.creating") : t("home.newProject.create")}
                  </button>
                </form>
                <div class="home-import">
                  <Show when={isDesktopShell()}>
                    <button class="btn btn-ghost" type="button" onClick={() => void openNativeDocument()} disabled={!online()}>
                      <FolderOpen size={14} aria-hidden="true" /> {t("document.open")}
                    </button>
                  </Show>
                  <button class="btn btn-ghost" type="button" onClick={() => setCstImportOpen(true)}
                    title={t("home.importCst.title")}>
                    <FileUp size={14} aria-hidden="true" /> {t("home.importCst.button")}
                  </button>
                  <span class="muted">{t("home.importCst.note")}</span>
                </div>
                <div class="home-import home-import-next">
                  <button class="btn btn-ghost" type="button" onClick={() => setPcbImportOpen(true)}
                    title={t("home.importPcb.title")}>
                    <CircuitBoard size={14} aria-hidden="true" /> {t("home.importPcb.button")}
                  </button>
                  <span class="muted">{t("home.importPcb.note")}</span>
                </div>
              </section>

              <section class="home-card">
                <h2><Box size={16} aria-hidden="true" /> {t("home.designs.title")}</h2>
                <Show when={designs().length}>
                  <div class="home-design-tools">
                    <label class="home-design-search">
                      <Search size={14} aria-hidden="true" />
                      <input autocomplete="off" type="search" aria-label={t("home.designs.search")} placeholder={t("home.designs.searchPlaceholder")}
                        value={designQuery()} onInput={(e) => setDesignQuery(e.currentTarget.value)} />
                    </label>
                    <label class="home-design-sort">
                      <span>{t("home.designs.sort")}</span>
                      <select aria-label={t("home.designs.sort")} value={designSort()} onChange={(e) => {
                        const next = e.currentTarget.value === "name" ? "name" : "modified";
                        setDesignSort(next);
                        persistHome("fairbeam.home.designSort", next);
                      }}>
                        <option value="modified">{t("home.designs.sort.modified")}</option>
                        <option value="name">{t("home.designs.sort.name")}</option>
                      </select>
                    </label>
                    <button id="home-favorites-only" class="chip-btn home-favorites-only" type="button" aria-pressed={favoritesOnly()} classList={{ active: favoritesOnly() }}
                      onClick={() => { const next = !favoritesOnly(); setFavoritesOnly(next); persistHome("fairbeam.home.favoritesOnly", String(next)); }}>
                      <Star size={13} aria-hidden="true" /> {t("home.designs.favoritesOnly")}
                    </button>
                  </div>
                </Show>
                <Show when={showUnknownModifiedNote()}><p class="home-modified-note muted" role="note">{t("home.designs.unknownModified")}</p></Show>
                <Show when={designs().length} fallback={<p class="muted">{t("home.designs.empty")}</p>}>
                  <Show when={shownDesigns().length} fallback={<p class="muted" role="status">{favoritesOnly() && !designQuery().trim() ? t("home.designs.noFavorites") : t("home.designs.noMatches")}</p>}>
                    <ul class="home-list" id="home-design-list" tabIndex={-1}>
                    <For each={displayedDesigns()}>{(m) => (
                      <li data-home-design={m.key} onContextMenu={(event) => designActions.open(event, m)} onKeyDown={(event) => designActions.keydown(event, m)}>
                        <Show when={confirming() === m.key} fallback={
                          <div class="home-row">
                            <Show when={!m.error} fallback={
                              <div class="home-item home-item-bad" title={m.error} aria-disabled="true">
                                <span class="home-item-name">{m.key}</span>
                                <span class="home-item-sub">{loadError(m.error!)}</span>
                              </div>
                            }>
                              <button id={`home-open-${m.key}`} class="home-item" onClick={() => enterDesign(m.key)}
                                aria-label={m.document ? `${m.model?.name ?? m.key}. ${t("home.designs.documentCopy", { path: projectLocation(m).full })}` : undefined}>
                                <span class="home-item-name" title={m.model?.name ?? m.key}>{m.model?.name ?? m.key}</span>
                                <span class="home-item-sub home-project-location" title={projectLocation(m).full}>
                                  {projectLocation(m).label}
                                </span>
                              </button>
                            </Show>
                            <button id={`home-favorite-${m.key}`} class="icon-btn icon-btn-sm home-favorite" data-home-favorite={m.key} aria-pressed={favoriteKeys().has(m.key)}
                              aria-label={t(favoriteKeys().has(m.key) ? "home.designs.unfavorite" : "home.designs.favorite", { name: m.model?.name ?? m.key })}
                              title={t(favoriteKeys().has(m.key) ? "home.designs.unfavorite" : "home.designs.favorite", { name: m.model?.name ?? m.key })}
                              onClick={(event) => toggleFavorite(m.key, event.currentTarget)}>
                              <Star size={14} fill={favoriteKeys().has(m.key) ? "currentColor" : "none"} aria-hidden="true" />
                            </button>
                            <button class="icon-btn icon-btn-sm home-rename" data-home-rename={m.key}
                              aria-label={t("home.designs.renameAria", { name: m.model?.name ?? m.key })} title={t("home.designs.renameTitle")}
                              onClick={() => designActions.rename(m)}><Pencil size={14} aria-hidden="true" /></button>
                            <button id={`home-delete-${m.key}`} class="icon-btn home-del" onClick={() => { setRemoveFiles(false); setDelNote(null); setConfirming(m.key); focusAfterRender(`home-keep-${m.key}`); }}
                              aria-label={t("home.designs.deleteAria", { name: m.model?.name ?? m.key })} title={t("home.designs.deleteTitle")}><Trash2 size={14} /></button>
                          </div>
                        }>
                          <div class="home-confirm" role="group" aria-label={t("home.designs.confirm", { name: m.model?.name ?? m.key })}
                            onKeyDown={(e) => { if (e.key === "Escape" && !deleting()) { e.preventDefault(); setConfirming(null); focusAfterRender(`home-delete-${m.key}`); } }}>
                            <span>{withName(t("home.designs.confirm"), m.model?.name ?? m.key)}{file()?.id === m.key && dirty() ? ` ${t("home.designs.unsavedLost")}` : ""} <span class="muted">{t("home.designs.movesToHistory")}</span></span>
                            <Show when={isDesktopShell() && m.document?.results_directory}>
                              <label class="home-remove-files">
                                <input type="checkbox" checked={removeFiles()} disabled={deleting()} onChange={e => setRemoveFiles(e.currentTarget.checked)} />
                                <span>{t("home.designs.archiveFiles")}<small>{t("home.designs.archiveNote")}</small>
                                  <small class="mono">{m.document!.path}</small>
                                  <small class="mono">{m.document!.results_directory}</small>
                                </span>
                              </label>
                            </Show>
                            <div class="cluster-sm">
                              <button class="btn btn-sm home-del-btn" disabled={deleting()} aria-label={t("home.designs.deleteAria", { name: m.model?.name ?? m.key })}
                                onClick={() => remove(m.key, m.file)}>{deleting() ? t("home.designs.deleting") : t("common.delete")}</button>
                              <button id={`home-keep-${m.key}`} class="btn btn-ghost btn-sm" disabled={deleting()}
                                aria-label={t("home.designs.keepAria", { name: m.model?.name ?? m.key })}
                                onClick={() => { setConfirming(null); focusAfterRender(`home-delete-${m.key}`); }}>{t("home.designs.keep")}</button>
                            </div>
                          </div>
                        </Show>
                      </li>
                    )}</For>
                    </ul>
                    <Show when={shownDesigns().length > 5}>
                      <div class="cluster-sm home-list-pagination">
                        <span class="muted" role="status">{t("home.designs.showing", { count: displayedDesigns().length, total: shownDesigns().length })}</span>
                        <Show when={designLimit() < shownDesigns().length}>
                          <button class="btn btn-ghost btn-sm" aria-controls="home-design-list" onClick={() => {
                            const next = shownDesigns()[designLimit()]; setDesignLimit(n => n + 5);
                            if (next) focusAfterRender(`home-open-${next.key}`);
                          }}>{t("home.designs.showMore")}</button>
                        </Show>
                        <Show when={designLimit() > 5}>
                          <button class="btn btn-ghost btn-sm" aria-controls="home-design-list" onClick={() => { setDesignLimit(5); focusAfterRender("home-design-list"); }}>{t("home.designs.showLess")}</button>
                        </Show>
                      </div>
                    </Show>
                  </Show>
                </Show>
                <designActions.Note />
                <Show when={delNote()}><p id="home-delete-note" class={delNote()!.tone === "bad" ? "rp-error" : "note home-del-note"}
                  role={delNote()!.tone === "bad" ? "alert" : "status"} tabIndex={-1}>{delNote()!.text}</p></Show>
                <h2 class="home-h2b" id="home-python-title"><FileCode size={16} aria-hidden="true" /> {t("home.python.title")}</h2>
                {/* the header's "Run a Python model…" scrolls here and focuses the first model
                    (runPythonFromStart); the highlighted note is only for a workspace without any */}
                <Show when={!pythonModels().length} fallback={<Show when={pythonHint()}>
                  <p id="home-python-hint" tabIndex={-1} class="muted" role="status">{t("home.python.choose")}</p>
                </Show>}>
                  <p id="home-python-hint" tabIndex={-1} class={pythonHint() ? "note home-python-hint" : "muted"} role={pythonHint() ? "status" : undefined}>{t("home.python.none")}</p>
                </Show>
                <ul class="home-list" id="home-python-list" aria-labelledby="home-python-title">
                  <For each={pythonModels()}>{(m) => (
                    <li><div class="home-row">
                      <button class="home-item" data-run-python-model={m.key} disabled={pythonDesignBusy()} onClick={() => runModel(m.key)}
                        title={m.readonly ? t("home.python.openExampleTitle") : t("home.python.openTitle")}>
                        <span class="home-item-name" title={m.model?.name ?? m.key}>{m.model?.name ?? m.key}</span>
                        <span class="home-item-sub"><Play size={11} aria-hidden="true" /> <span class="mono">{m.file}</span>
                          <Show when={m.readonly}><span class="home-item-tag">{t("home.python.exampleTag")}</span></Show></span>
                      </button>
                      <Show when={m.readonly} fallback={
                        <button class="btn btn-ghost btn-sm home-copy home-python-design" data-python-model={m.key} disabled={!online() || pythonDesignBusy()}
                          onClick={() => void openPythonAsDesign(m.key)} title={t("home.python.openDesignTitle")}>
                          <PenTool size={14} aria-hidden="true" /><span>{t("home.python.openDesign")}</span>
                        </button>
                      }>
                        <button class="btn btn-ghost btn-sm home-copy home-python-design" data-python-model={m.key} disabled={!online() || pythonDesignBusy()}
                          onClick={() => openExampleCopy(m.key)} title={t("home.python.copyExampleTitle")}>
                          <CopyPlus size={14} aria-hidden="true" /><span>{t("home.examples.openAsNew")}</span>
                        </button>
                      </Show>
                    </div></li>
                  )}</For>
                </ul>
                <Show when={pythonConversionError()}>
                  <div class="stack-sm" role="alert">
                    <p class="rp-error">{t("home.python.designFailed", { error: pythonConversionError()!.message })}</p>
                    <button class="btn btn-ghost btn-sm" onClick={() => void openPythonCode()}>{t("home.python.openCode")}</button>
                  </div>
                </Show>
                <Show when={pythonDesignBusy()}><p class="note" role="status">{t("home.python.openingDesign")}</p></Show>
                <button class="btn btn-ghost btn-sm" disabled={pythonDesignBusy()} onClick={newPythonModel} title={t("home.python.newTitle")}><Plus size={13} aria-hidden="true" /> {t("home.python.new")}</button>
              </section>
            </div>
          </Show>
        </Show>

        <section class="home-card home-examples" aria-labelledby="home-examples-title">
          <h2 id="home-examples-title"><FolderOpen size={16} aria-hidden="true" /> {t("home.examples.title")}</h2>
          <Show when={exampleList().length} fallback={
            <p class="muted" role="status">{t(DEMO || isDesktopShell() ? "home.examples.empty" : "home.examples.emptyServer")}</p>
          }>
            <For each={exampleList()}>{(group, g) => (
              <div class="home-ex-group" role="group" aria-labelledby={`home-ex-group-${g()}`}>
                <h3 id={`home-ex-group-${g()}`} class="home-tpl-label">{group.label}</h3>
                <ul class="home-list home-list-cols">
                  <For each={group.items}>{(p) => {
                    const model = () => examples().find((e) => e.file === p.file)?.model;
                    const sourceModel = () => exampleSourceFor(models(), model());
                    const copyReason = () => !online() ? t("examples.copy.cantOpen", { reason: t("examples.copy.noServer") })
                      : !sourceModel() ? t("home.examples.noSource") : null;
                    return <li>
                      <div class="home-row home-example-row">
                        <button class="home-item" onClick={() => openUserProject(p.file)} title={p.file}>
                          <span class="home-item-name" title={p.label}>{p.label}</span>
                          <span class="home-item-sub">{[p.detail, p.results ? "" : t("home.examples.geometryOnly")].filter(Boolean).join(" · ")}</span>
                        </button>
                        <button class="btn btn-ghost btn-sm home-copy" disabled={!!copyReason()} data-example-copy={p.file}
                          aria-label={t("home.examples.openAsNewAria", { name: p.label })} title={copyReason() ?? t("home.examples.copyTitle")}
                          onClick={() => { if (sourceModel()) openExampleCopy(sourceModel()!.key, p.file); }}>
                          <CopyPlus size={14} aria-hidden="true" /> {t("home.examples.createCopy")}
                        </button>
                      </div>
                    </li>;
                  }}</For>
                </ul>
              </div>
            )}</For>
          </Show>
        </section>

        <footer class="home-foot">
          <MessageSquare size={14} aria-hidden="true" />
          <span>{t("home.feedback.label")}</span>
          <FeedbackLink kind="bug" class="home-foot-link" title={t("home.feedback.bugTitle")}>{t("home.feedback.bug")}</FeedbackLink>
          <span aria-hidden="true">·</span>
          <FeedbackLink kind="feature" class="home-foot-link" title={t("home.feedback.featureTitle")}>{t("home.feedback.feature")}</FeedbackLink>
        </footer>
      </div>
      <designActions.View />
      {/* a new Python model opens as a linked design (openPythonAsDesign above); the dialog says so */}
      <Show when={dialog() && creatingModel() !== undefined}><NewModelDialog opensDesign /></Show>
    </main>
  );
}
