// A 3 x 2 E-field map with its phasor (a circular polarization), as python/fairbeam/field_planes.py
// writes it: none of the bundled example bundles carries field planes.
export function fieldMap() {
  const ex = { re: [100, 0, -100, 50, 0, 25], im: [0, 100, 0, 0, -50, 25] };
  const ey = { re: ex.im.map((v) => -v), im: ex.re.slice() };
  const components = [ex, ey, { re: Array(6).fill(0), im: Array(6).fill(0) }];
  const bytes = new Int8Array(6 * 3 * 2);
  for (let px = 0; px < 6; px++) components.forEach((c, k) => {
    bytes[(px * 3 + k) * 2] = Math.round((127 * c.re[px]) / 100);
    bytes[(px * 3 + k) * 2 + 1] = Math.round((127 * c.im[px]) / 100);
  });
  return {
    quantity: 'E', component: 'abs', normal: 'z', axis: 2, u_axis: 0, v_axis: 1, position_mm: 2.5, requested_mm: 2.524,
    f: 2.45e9, u_range: [-10, 10], v_range: [-5, 5], nu: 3, nv: 2, unit: 'V/m',
    normalization: '1 W incident power at the driven port (peak phasor)', max: 1000, magnitude: [[1000, 100, 10], [1, 0, 500]], port: 1,
    phasor: { components: ['x', 'y', 'z'], peak: 100, data: Buffer.from(bytes.buffer).toString('base64') },
  };
}
