// Check the dated offline fallback against the same rules as the live counts.
import assert from "node:assert/strict";
import { readFileSync } from "node:fs";
import { summarizeInstallers } from "../api/_github.js";

const read = (path) => readFileSync(new URL(path, import.meta.url), "utf8");
const html = read("../landing/index.html");
const release = "0.9.0";
const preview = "0.9.1-preview.1";
const stars = 46;

// 2026-12-12. Version, setup.exe and DMG downloads.
const counts = [
  ["0.7.0", 7, 7],
  ["0.7.1", 3, 2],
  ["0.7.2", 16, 12],
  ["0.7.3", 6, 3],
  ["0.7.4", 8, 5],
  ["0.7.5", 65, 24],
  ["0.7.6", 2, 0],
  ["0.7.7", 6, 3],
  ["0.7.8", 11, 5],
  ["0.8.0", 5, 3],
  ["0.8.1", 13, 4],
  ["0.8.2", 15, 4],
  ["0.8.3", 96, 26],
  ["0.8.4", 4, 0],
  ["0.8.5", 136, 35],
  ["0.8.6", 370, 88],
  ["0.9.0", 12, 3],
];
const snapshot = summarizeInstallers(counts.map(([version, windows, mac]) => ({
  tag_name: "v" + version,
  assets: [
    { name: "fairbeam_" + version + "_windows-x64-setup.exe", download_count: windows },
    ...(mac ? [{ name: "fairbeam_" + version + "_macos-arm64.dmg", download_count: mac }] : []),
  ],
})));
assert.equal(snapshot.releases, counts.length);
const { total, tests, downloads: rounded } = snapshot;
assert.deepEqual(snapshot, { releases: 17, total: 999, tests: 51, downloads: 900 });
assert.ok(html.includes("https://github.com/ismailakdag/fairbeam/stargazers"));
assert.ok(html.includes('<time datetime="2026-12-12">'));
for (const [field, number] of Object.entries({ stars, ...snapshot })) {
  const value = (field === "downloads" ? "≈" : "") + number;
  assert.ok(html.includes('data-count="' + field + '">' + value + '<'), field);
}

const base = "https://github.com/ismailakdag/fairbeam-releases/releases/download/v";
const stable = html.split('class="dl-cards"')[1].split('class="linux-preview"')[0];
const linux = html.split('class="linux-preview"')[1].split("</div>")[0];
for (const suffix of ["windows-x64-setup.exe", "macos-arm64.dmg"]) {
  assert.ok(stable.includes(`${base}${release}/fairbeam_${release}_${suffix}`));
}
assert.ok(!stable.includes(preview));
assert.ok(linux.includes(`${base}${preview}/fairbeam_${preview}_linux-x64.AppImage`));
for (const [section, version] of [[stable, release], [linux, preview]]) {
  assert.ok(section.includes(`${base}${version}/SHA256SUMS.txt`));
}
console.log(`Release links verified. ${total} downloads minus ${tests} known tests, rounded down to ${rounded}. ${stars} stars.`);
