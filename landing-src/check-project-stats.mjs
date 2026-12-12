// Offline checks. Run with node landing-src/check-project-stats.mjs.
import assert from "node:assert/strict";
import { createStatsHandler, fetchReleases, summarizeInstallers } from "../api/_github.js";

const asset = (name, download_count) => ({ name, download_count });
function release(version, windows, mac, body = null) {
  const assets = [asset(`fairbeam_${version}_windows-x64-setup.exe`, windows)];
  if (mac !== undefined) assets.push(asset(`fairbeam_${version}_macos-arm64.dmg`, mac));
  return { tag_name: `v${version}`, draft: false, prerelease: false, assets, body };
}

const marker = "<!-- fairbeam-tests windows=51 macos=0 -->";
const windowsOnly = release("1.0.0", 1049, undefined, marker);
const ignored = [
  { ...release("2.0.0", 500), draft: true },
  { ...release("2.0.1", 500), prerelease: true },
  release("2.0.2-preview.1", 500),
  { ...release("2.0.3", 500), assets: [
    asset("fairbeam_2.0.3_windows-x64-setup.exe.sig", 500), asset("fairbeam_2.0.3_macos-arm64.app.tar.gz", 500),
    asset("fairbeam_2.0.3_linux-x64.AppImage", 500), asset("fairbeam_2.0.4_macos-arm64.dmg", 500),
  ] },
];
const expected = { releases: 1, total: 1049, tests: 51, downloads: 900 };
assert.deepEqual(summarizeInstallers([windowsOnly, ...ignored]), expected);
assert.deepEqual(summarizeInstallers([release("1.0.0", 1051, undefined, marker)]),
  { ...expected, total: 1051, downloads: 1000 });
assert.equal(summarizeInstallers([release("0.9.0", 10, 10)]).tests, 5);
assert.equal(summarizeInstallers([release("0.9.0", 1, 10, "<!-- fairbeam-tests windows=2 macos=1 -->")]).tests, 2);
assert.throws(() => summarizeInstallers(ignored));
assert.throws(() => summarizeInstallers([windowsOnly, windowsOnly]));
assert.throws(() => summarizeInstallers([{ ...windowsOnly, assets: [] }, windowsOnly]));
assert.throws(() => summarizeInstallers([{ ...windowsOnly, assets: [...windowsOnly.assets, ...windowsOnly.assets] }]));
for (const bad of [-1, 1.5, "12", null]) assert.throws(() => summarizeInstallers([release("1.0.0", bad)]));

const repo = "https://api.github.com/repos/ismailakdag/fairbeam";
const page = `${repo}-releases/releases?per_page=100&page=`;
const first = Array.from({ length: 100 }, (_, i) => release(`3.0.${i}-preview.1`, 50));
const calls = [];
let failPageTwo = false, stars = 46;
async function github(url, { headers, signal }) {
  calls.push(url);
  assert.ok(signal instanceof AbortSignal);
  assert.ok(!new Headers(headers).has("authorization"));
  if (url === repo) return Response.json({ stargazers_count: stars });
  if (url === page + 1) return Response.json(first);
  assert.equal(url, page + 2);
  return failPageTwo ? new Response(null, { status: 403 }) : Response.json([windowsOnly]);
}

let now = Date.parse("2026-12-13T00:00:00Z");
const get = createStatsHandler(github, () => now);
const request = new Request("https://fairbeam.org/api/project-stats?page=42", { headers: { authorization: "visitor" } });
const snapshot = { ...expected, stars, asOf: new Date(now).toISOString() };
const [a, b] = await Promise.all([get(request), get(request)]);
assert.deepEqual(await a.json(), snapshot);
assert.deepEqual(await b.json(), snapshot);
assert.match(a.headers.get("Vercel-CDN-Cache-Control"), /s-maxage=21600/);
now += 14 * 60_000;
assert.deepEqual(await (await get(request)).json(), snapshot);
assert.deepEqual(calls, [repo, page + 1, page + 2]);

// A failed second page must never replace a complete snapshot or advance its timestamp.
failPageTwo = true;
stars++;
now += 60_000;
const stale = await get(request);
assert.deepEqual(await stale.json(), snapshot);
assert.match(stale.headers.get("Vercel-CDN-Cache-Control"), /s-maxage=300/);
now += 4 * 60_000;
assert.deepEqual(await (await get(request)).json(), snapshot);
assert.equal(calls.length, 6);
await assert.rejects(fetchReleases(github, new AbortController().signal), /403/);
await assert.rejects(fetchReleases(async () => Response.json({ message: "unexpected payload" })));
const cold = await createStatsHandler(github, () => now)(request);
assert.equal(cold.status, 503);
assert.equal(cold.headers.get("Cache-Control"), "no-store");
failPageTwo = false;
now += 60_000;
assert.deepEqual(await (await get(request)).json(), { ...snapshot, stars, asOf: new Date(now).toISOString() });
console.log("Project stats verified offline: installers, pagination, caching and recovery.");
