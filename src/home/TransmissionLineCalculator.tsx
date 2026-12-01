import { batch, createMemo, createSignal, For, Show } from "solid-js";
import NumberField from "../components/NumberField";
import { fmt, t } from "../i18n";
import {
  analyzeTransmissionLine, synthesizeTransmissionLine, transmissionLineDefaults,
  TRANSMISSION_LINE_KINDS, type TransmissionLineError, type TransmissionLineInput,
  type TransmissionLineKind,
} from "../lib/transmissionLine";
import "./transmission-line.css";

type FieldName = Exclude<keyof TransmissionLineInput, "kind">;
type Entries = Record<FieldName, string>;
// Keep computed values lossless when they become editable inputs. Display formatting
// belongs only to the result readouts, especially at model admission boundaries.
const entry = (n: number) => n.toString();
const entries = (input: TransmissionLineInput): Entries => ({
  epsilonR: entry(input.epsilonR), heightMm: entry(input.heightMm), widthMm: entry(input.widthMm),
  gapMm: entry(input.gapMm), frequencyGHz: entry(input.frequencyGHz), lengthMm: entry(input.lengthMm),
});
const numeric = (value: string) => value.trim() === "" ? NaN : Number(value);
const display = (value: number) => fmt.num(value, Math.min(100, Math.max(0, 6 - Math.floor(Math.log10(Math.abs(value) || 1)))));

/** Offline analysis and synthesis share the same declared line model and dimensions. */
export default function TransmissionLineCalculator() {
  const [kind, setKind] = createSignal<TransmissionLineKind>("microstrip");
  const [values, setValues] = createSignal<Entries>(entries(transmissionLineDefaults("microstrip")));
  const [targetImpedance, setTargetImpedance] = createSignal("50");
  const [targetPhase, setTargetPhase] = createSignal("90");
  const [synthesisError, setSynthesisError] = createSignal<TransmissionLineError>();
  const [outcome, setOutcome] = createSignal<"" | "analyzed" | "synthesized" | "example">("");
  const input = (): TransmissionLineInput => ({ kind: kind(), epsilonR: numeric(values().epsilonR),
    heightMm: numeric(values().heightMm), widthMm: numeric(values().widthMm), gapMm: numeric(values().gapMm),
    frequencyGHz: numeric(values().frequencyGHz), lengthMm: numeric(values().lengthMm) });
  const analysis = createMemo(() => analyzeTransmissionLine(input()));
  const result = () => { const r = analysis(); return r.ok ? r : undefined; };
  const error = () => synthesisError() ?? (analysis().ok ? undefined : (analysis() as { ok: false; error: TransmissionLineError }).error);
  const hasGap = () => kind() === "cpw" || kind() === "grounded_cpw";
  const clearOutcome = () => { setSynthesisError(undefined); setOutcome(""); };
  const edit = (field: FieldName, value: string) => { setValues(previous => ({ ...previous, [field]: value })); clearOutcome(); };
  const invalid = (field: FieldName | "targetImpedanceOhm" | "targetPhaseDeg") => {
    const e = error();
    return e === field || (field === "epsilonR" && e === "slotlineMaterialRange") ||
      (field === "widthMm" && (e === "slotlineWidthRange" || e === "geometryRange")) ||
      (field === "frequencyGHz" && (e === "slotlineFrequencyRange" || e === "quasiStaticRange")) ||
      (field === "targetImpedanceOhm" && (e === "unreachableImpedance" || e === "ambiguousImpedance"));
  };
  const loadExample = (next = kind()) => {
    const defaults = transmissionLineDefaults(next), value = analyzeTransmissionLine(defaults);
    batch(() => {
      setKind(next); setValues(entries(defaults)); setTargetPhase("90");
      setTargetImpedance(value.ok ? entry(value.impedanceOhm) : "50");
      setSynthesisError(undefined); setOutcome("example");
    });
  };
  const analyze = () => {
    const r = analysis(); if (!r.ok) return;
    batch(() => { setTargetImpedance(entry(r.impedanceOhm)); setTargetPhase(entry(r.phaseDeg)); setSynthesisError(undefined); setOutcome("analyzed"); });
  };
  const synthesize = () => {
    const r = synthesizeTransmissionLine({ ...input(), targetImpedanceOhm: numeric(targetImpedance()), targetPhaseDeg: numeric(targetPhase()) });
    if (!r.ok) { setSynthesisError(r.error); setOutcome(""); return; }
    batch(() => {
      setValues(previous => ({ ...previous, widthMm: entry(r.input.widthMm), lengthMm: entry(r.input.lengthMm) }));
      setSynthesisError(undefined); setOutcome("synthesized");
    });
  };
  const Field = (props: { name: FieldName; label: string; step?: string }) => <label class="txline-field">
    <span>{props.label}</span><NumberField id={`txline-${props.name}`} class="rp-input" value={values()[props.name]}
      step={props.step ?? "0.1"} aria-invalid={invalid(props.name)} aria-describedby="txline-error txline-scope"
      onInput={e => edit(props.name, e.currentTarget.value)} />
  </label>;

  return <details class="txline-calculator" data-testid="transmission-line-calculator">
    <summary>{t("txline.title")}</summary>
    <p class="muted">{t("txline.intro")}</p>
    <div class="txline-heading">
      <label class="txline-field"><span>{t("txline.kind")}</span>
        <select class="rp-input" id="txline-kind" value={kind()} aria-describedby="txline-kind-note" onChange={e => loadExample(e.currentTarget.value as TransmissionLineKind)}>
          <For each={TRANSMISSION_LINE_KINDS}>{k => <option value={k}>{t(`txline.kind.${k}`)}</option>}</For>
        </select>
      </label>
      <button class="btn btn-sm" onClick={() => loadExample()}>{t("txline.reset")}</button>
    </div>
    <p id="txline-kind-note" class="note">{t("txline.typeChange")}</p>
    <div class="txline-materials">
      <Field name="epsilonR" label={t("txline.epsilonR")} />
      <Field name="heightMm" label={t(kind() === "stripline" ? "txline.planeSeparation" : "txline.heightMm")} />
      <Field name="frequencyGHz" label={t("txline.frequencyGHz")} step="0.01" />
    </div>
    <div class="txline-columns">
      <fieldset class="txline-group"><legend>{t("txline.physical")}</legend>
        <Field name="widthMm" label={t(kind() === "slotline" ? "txline.slotWidthMm" : "txline.widthMm")} step="0.01" />
        <Show when={hasGap()}><Field name="gapMm" label={t("txline.gapMm")} step="0.01" /></Show>
        <Field name="lengthMm" label={t("txline.lengthMm")} />
        <button class="btn" data-testid="txline-analyze" disabled={!analysis().ok} onClick={analyze}>{t("txline.analyze")}</button>
        <p class="note">{t("txline.analyzeHint")}</p>
      </fieldset>
      <fieldset class="txline-group"><legend>{t("txline.electrical")}</legend>
        <label class="txline-field"><span>{t("txline.targetImpedanceOhm")}</span>
          <NumberField class="rp-input" id="txline-targetImpedanceOhm" value={targetImpedance()} step="1"
            aria-invalid={invalid("targetImpedanceOhm")} aria-describedby="txline-error" onInput={e => { setTargetImpedance(e.currentTarget.value); clearOutcome(); }} />
        </label>
        <label class="txline-field"><span>{t("txline.targetPhaseDeg")}</span>
          <NumberField class="rp-input" id="txline-targetPhaseDeg" value={targetPhase()} step="1"
            aria-invalid={invalid("targetPhaseDeg")} aria-describedby="txline-error" onInput={e => { setTargetPhase(e.currentTarget.value); clearOutcome(); }} />
        </label>
        <button class="btn" data-testid="txline-synthesize" onClick={synthesize}>{t("txline.synthesize")}</button>
        <p class="note">{t(hasGap() ? "txline.synthesizeGapHint" : "txline.synthesizeHint")}</p>
      </fieldset>
    </div>
    <p id="txline-error" class="rp-error txline-message" role="status">{error() ? t(`txline.error.${error()}`) : ""}</p>
    <p class="note txline-message" role="status">{outcome() ? t(`txline.${outcome()}`) : ""}</p>
    <div class="txline-results-row">
      <CrossSection kind={kind()} />
      <div class="txline-output" aria-label={t("txline.currentResult")}>
        <h3>{t("txline.currentResult")}</h3>
        <Show when={result()} fallback={<p class="note">{t("txline.noResult")}</p>}>{r => <dl class="kv">
          <dt>{t("txline.impedanceOhm")}</dt><dd data-testid="txline-impedance">{display(r().impedanceOhm)} Ω</dd>
          <dt>{t("txline.phaseDeg")}</dt><dd data-testid="txline-phase">{display(r().phaseDeg)}°</dd>
          <dt>{t("txline.effectivePermittivity")}</dt><dd>{display(r().effectivePermittivity)}</dd>
          <dt>{t("txline.wavelengthMm")}</dt><dd>{display(r().wavelengthMm)} mm</dd>
          <dt>{t("txline.delayPs")}</dt><dd>{display(r().delayPs)} ps</dd>
        </dl>}</Show>
      </div>
    </div>
    <div id="txline-scope" class="txline-scope">
      <p class="note">{t("txline.scope")}</p>
      <p class="note">{t(`txline.geometry.${kind()}`)}</p>
      <Show when={kind() === "slotline"} fallback={<p class="note">{t("txline.quasiStaticRange")}</p>}><p class="note">{t("txline.slotlineRange")}</p></Show>
      <Show when={result()}>{r => <p class="note">{t("txline.model", { model: t(`txline.model.${r().model}`) })}</p>}</Show>
    </div>
  </details>;
}

/** A dimensional cross-section, deliberately schematic rather than a computed mesh. */
function CrossSection(props: { kind: TransmissionLineKind }) {
  const cpw = () => props.kind === "cpw" || props.kind === "grounded_cpw";
  const bottom = () => props.kind === "microstrip" || props.kind === "stripline" || props.kind === "grounded_cpw";
  const upper = () => props.kind === "stripline";
  const slot = () => props.kind === "slotline";
  return <figure class="txline-section">
    <svg viewBox="0 0 300 150" role="img" aria-label={t(`txline.section.${props.kind}`)}>
      <rect class="txline-substrate" x="28" y="45" width="244" height="70" />
      <Show when={bottom()}><path class="txline-metal" d="M28 115H272" /></Show>
      <Show when={upper()}><path class="txline-metal" d="M28 45H272" /></Show>
      <Show when={cpw()}><path class="txline-metal" d="M28 45H92M208 45H272" /></Show>
      <Show when={slot()} fallback={<path class="txline-metal" d={upper() ? "M113 80H187" : "M113 45H187"} />}>
        <path class="txline-metal" d="M28 45H133M167 45H272" />
      </Show>
      <path class="txline-dimension" d="M14 45V115M9 45H19M9 115H19" /><text x="7" y="84" text-anchor="middle">h</text>
      <path class="txline-dimension" d={slot() ? "M133 29H167M133 24V34M167 24V34" : upper() ? "M113 66H187M113 61V71M187 61V71" : "M113 29H187M113 24V34M187 24V34"} />
      <text x="150" y={upper() ? 58 : 21} text-anchor="middle">w</text>
      <Show when={cpw()}><path class="txline-dimension" d="M92 29H113M92 24V34M113 24V34" /><text x="102.5" y="21" text-anchor="middle">s</text></Show>
      <text x="244" y="101" text-anchor="middle">εr</text>
    </svg>
    <figcaption class="note">{t("txline.schematic")}</figcaption>
  </figure>;
}
