// Only public GitHub data. Never forward request headers or send the install-count credentials.
export const RELEASES_REPO = "ismailakdag/fairbeam-releases";
const api = "https://api.github.com/repos/";
async function github(path, request, signal) {
  const response = await request(api + path, {
    headers: { accept: "application/vnd.github+json", "x-github-api-version": "2022-11-28" },
    signal,
  });
  if (!response.ok) throw new Error(`GitHub HTTP ${response.status}`);
  return response.json();
}

// Also used by the release reporting CLI. Do not publish a partial sum on a failed page.
export async function fetchReleases(request = fetch, signal) {
  const releases = [];
  for (let page = 1; ; page++) {
    const batch = await github(`${RELEASES_REPO}/releases?per_page=100&page=${page}`, request, signal);
    if (!Array.isArray(batch)) throw new Error("Invalid GitHub release page");
    releases.push(...batch);
    if (batch.length < 100) return releases;
  }
}

// Documented installer checks as of 2026-12-12, [Windows, macOS]. GitHub reports
// aggregate downloads only. A release note can supply updated totals without a deploy.
const knownTests = {
  "0.7.0": [2, 1], "0.7.1": [1, 1], "0.7.2": [1, 1], "0.7.3": [2, 1],
  "0.7.4": [2, 1], "0.7.5": [2, 1], "0.7.6": [0, 0], "0.7.7": [2, 1],
  "0.7.8": [2, 1], "0.8.0": [2, 1], "0.8.1": [2, 1], "0.8.2": [2, 1],
  "0.8.3": [3, 1], "0.8.4": [2, 0], "0.8.5": [3, 1], "0.8.6": [2, 3],
  "0.9.0": [3, 2],
};

function count(value) {
  if (!Number.isSafeInteger(value) || value < 0) throw new Error("Invalid GitHub count");
  return value;
}

export function summarizeInstallers(releases) {
  const seen = new Set();
  let total = 0, tests = 0, published = 0;
  for (const { tag_name, prerelease, draft, assets, body } of releases) {
    if (draft || prerelease || !/^v\d+\.\d+\.\d+$/.test(tag_name)) continue;
    const version = tag_name.slice(1);
    if (seen.has(version)) throw new Error("Duplicate GitHub release");
    seen.add(version);
    const marker = body?.match(/<!--\s*fairbeam-tests windows=(\d+) macos=(\d+)\s*-->/);
    const deductions = marker ? [count(Number(marker[1])), count(Number(marker[2]))] : knownTests[version] ?? [0, 0];
    const names = new Set();
    for (const { name, download_count } of assets) {
      const platform = name === `fairbeam_${version}_windows-x64-setup.exe` ? 0
        : name === `fairbeam_${version}_macos-arm64.dmg` ? 1 : -1;
      if (platform < 0) continue;
      if (names.has(name)) throw new Error("Duplicate installer");
      names.add(name);
      total += count(download_count);
      tests += Math.min(download_count, deductions[platform]);
    }
    if (names.size) published++;
  }
  if (!published) throw new Error("No stable installers");
  return { releases: published, total: count(total), tests, downloads: Math.floor((total - tests) / 100) * 100 };
}

async function readStats(request, now) {
  const signal = AbortSignal.timeout(6000);
  const [repo, releases] = await Promise.all([
    github("ismailakdag/fairbeam", request, signal),
    fetchReleases(request, signal),
  ]);
  return { stars: count(repo.stargazers_count), ...summarizeInstallers(releases), asOf: new Date(now()).toISOString() };
}

// The CDN serves normal traffic. Coalesce simultaneous misses within a warm
// function and back off after errors, keeping the actual date on stale data.
export function createStatsHandler(request = fetch, now = Date.now) {
  let snapshot, pending, refreshAt = 0, failed = false;
  async function refresh() {
    try {
      snapshot = await readStats(request, now);
      failed = false;
    } catch {
      failed = true;
    } finally {
      refreshAt = now() + (failed ? 5 : 15) * 60_000;
      pending = undefined;
    }
  }

  return async function GET() {
    if (now() >= refreshAt) await (pending ??= refresh());
    if (!snapshot) return Response.json({ error: "GitHub counts unavailable" }, {
      status: 503, headers: { "Cache-Control": "no-store" },
    });
    return Response.json(snapshot, { headers: {
      "Cache-Control": failed ? "public, max-age=60" : "public, max-age=900",
      "Vercel-CDN-Cache-Control": failed ? "public, s-maxage=300" : "public, s-maxage=21600, stale-while-revalidate=86400",
    } });
  };
}
