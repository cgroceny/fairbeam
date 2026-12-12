// Run with node landing-src/check-release.mjs. This local check is not shipped to visitors.
// On publication, read download_count from the fairbeam-releases assets and
// stargazers_count from ismailakdag/fairbeam. Only count stable setup EXEs and
// DMGs. Update the dated snapshot, the English HTML and the Turkish copy together.
// Subtract only documented test downloads. GitHub doesn't identify downloaders.
import assert from "node:assert/strict";
import { readFileSync } from "node:fs";

const read = (path) => readFileSync(new URL(path, import.meta.url), "utf8");
const html = read("../landing/index.html");
const tr = read("../landing/language.js");
const release = "0.9.0";
const preview = "0.9.1-preview.1";
const stars = 46;

// 2026-12-12. Version, setup.exe, dmg, known Windows tests, known Mac tests.
const counts = [
  ["0.7.0", 7, 7, 2, 1],
  ["0.7.1", 3, 2, 1, 1],
  ["0.7.2", 16, 12, 1, 1],
  ["0.7.3", 6, 3, 2, 1],
  ["0.7.4", 8, 5, 2, 1],
  ["0.7.5", 65, 24, 2, 1],
  ["0.7.6", 2, 0, 0, 0],
  ["0.7.7", 6, 3, 2, 1],
  ["0.7.8", 11, 5, 2, 1],
  ["0.8.0", 5, 3, 2, 1],
  ["0.8.1", 13, 4, 2, 1],
  ["0.8.2", 15, 4, 2, 1],
  ["0.8.3", 96, 26, 3, 1],
  ["0.8.4", 4, 0, 2, 0],
  ["0.8.5", 136, 35, 3, 1],
  ["0.8.6", 370, 88, 2, 3],
  ["0.9.0", 12, 3, 3, 2],
];

let total = 0, tests = 0;
assert.equal(new Set(counts.map(([version]) => version)).size, counts.length);
for (const [version, win, mac, testWin, testMac] of counts) {
  assert.match(version, /^\d+\.\d+\.\d+$/);
  assert.ok([win, mac, testWin, testMac].every((n) => Number.isInteger(n) && n >= 0));
  assert.ok(testWin <= win && testMac <= mac, version);
  total += win + mac;
  tests += testWin + testMac;
}
const rounded = Math.floor((total - tests) / 100) * 100;
const stats = html.split('class="project-stats">')[1].split("</div>")[0];
assert.ok(stats.includes("https://github.com/ismailakdag/fairbeam/stargazers"));
assert.ok(stats.includes(`<strong>${stars}</strong>`));
assert.ok(stats.includes(`<strong>≈${rounded}</strong>`));
const explanation = html.split('id="project-counts"')[1].split("</div>")[0];
const translated = tr.split("\n").find((line) => line.includes("known test downloads"))?.split('", "')[1];
for (const number of [total, counts.length, tests, rounded]) {
  assert.ok(explanation.includes(String(number)) && translated?.includes(String(number)), String(number));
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
