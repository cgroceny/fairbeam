import { createEffect, createMemo, createSignal, For, on, Show } from 'solid-js';
import NumberField from '../components/NumberField';
import { t } from '../i18n';
import { canTrim, feedMatch, trimEstimate } from './feedTuning';
import type { CalculatorInput } from './antennaDimensions';

const number = (text: string) => text.trim() ? Number(text) : NaN;
const format = (value: number) => Number(value.toPrecision(7)).toString();

export default function AntennaTuning(props: { input: CalculatorInput; apply: (k: number) => void }) {
  const [observed, setObserved] = createSignal('');
  const [r, setR] = createSignal(''), [x, setX] = createSignal('');
  const [reference, setReference] = createSignal('50'), [velocity, setVelocity] = createSignal('1');
  // A different geometry or frequency requires fresh measurements.
  createEffect(on(() => props.input, () => { setObserved(''); setR(''); setX(''); }));
  const trim = createMemo(() => trimEstimate(props.input, number(observed())));
  const match = createMemo(() => feedMatch(props.input.frequencyGHz, number(r()), number(x()),
    number(reference()), number(velocity())));

  return <details class="antenna-tuning">
    <summary>{t('antennaCalc.tuning')}</summary>
    <Show when={canTrim(props.input.kind)}>
      <h3>{t('antennaCalc.trim')}</h3>
      <p class="note">{t('antennaCalc.trimHint')}</p>
      <div class="antenna-calc-grid">
        <div class="antenna-calc-inputs">
          <label>{t('antennaCalc.observed')}<NumberField class="rp-input" value={observed()}
            aria-invalid={!!observed() && !trim()} aria-describedby="trim-status"
            onInput={e => setObserved(e.currentTarget.value)} /></label>
        </div>
        <div>
          <p role="status" id="trim-status">{trim() ? t('antennaCalc.trimResult', {
            length: format(trim()!.lengthMm), k: format(trim()!.shortening)
          }) : observed() ? t('antennaCalc.trimError') : ''}</p>
          <button type="button" class="btn" disabled={!trim() || trim()!.shortening === props.input.shortening}
            onClick={() => props.apply(trim()!.shortening)}>{t('antennaCalc.trimApply')}</button>
        </div>
      </div>
    </Show>
    <h3>{t('antennaCalc.matchTitle', { f: String(props.input.frequencyGHz) })}</h3>
    <p class="note">{t('antennaCalc.matchHint')}</p>
    <div class="antenna-calc-grid">
      <div class="antenna-calc-inputs">
        <label>{t('antennaCalc.r')}<NumberField class="rp-input" value={r()} onInput={e => setR(e.currentTarget.value)} /></label>
        <label>{t('antennaCalc.x')}<NumberField class="rp-input" value={x()} onInput={e => setX(e.currentTarget.value)} /></label>
        <label>{t('necTransfer.reference')}<NumberField class="rp-input" value={reference()} onInput={e => setReference(e.currentTarget.value)} /></label>
        <label>{t('antennaCalc.velocity')}<NumberField class="rp-input" value={velocity()} onInput={e => setVelocity(e.currentTarget.value)} /></label>
      </div>
      <div aria-live="polite">
        <Show when={match()} fallback={<p class="note">{t('antennaCalc.matchRanges')}</p>}>{m => <>
          <p>{t('antennaCalc.directVSWR')} <span class="mono">{format(m().vswr)}</span></p>
          <Show when={m().networks.length} fallback={<p class="note">{t(m().direct ? 'matching.bypass' : 'antennaCalc.noReliableMatch')}</p>}>
            <Show when={m().omitted}><p class="note">{t('antennaCalc.matchOmitted')}</p></Show>
            <p class="note">{t('antennaCalc.order')}</p>
            <ul><For each={m().networks}>{n => <li>
              <strong>{t(`matching.${n.label}`)}</strong>
              <div>{n.lineMm !== null ? `${n.lineZ} Ω · ${n.lineMm} mm` :
                n.parts.map(p => `${n.parts.length === 1 ? '' : t(`matching.${p.location}`) + ' '}${p.display} ${p.kind === 'L' ? 'nH' : 'pF'}`).join(' → ')}</div>
            </li>}</For></ul>
          </Show>
        </>}</Show>
      </div>
    </div>
  </details>;
}
