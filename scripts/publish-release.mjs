#!/usr/bin/env node
// Publishes installers to the public release repository (ismailakdag/fairbeam-releases) and merges
// the updater manifest latest.json. Only release files are public. See docs/RELEASES.md.
//
//   node scripts/publish-release.mjs --version 0.2.0 [--notes-file notes.md] [--summary "text"]
//     [--asset windows-x86_64=<setup.exe>]        signed updater artifact (<file>.sig beside it)
//     [--asset linux-x86_64=<bundle.AppImage>]    Tauri 2 raw AppImage and its adjacent .sig
//     [--file <path>[=<published name>]]          plain download without an updater entry
//     [--repo ismailakdag/fairbeam-releases] [--latest=false] [--dry-run]
//
// Published files are named fairbeam_<version>_<platform>; the
// release title is "Fairbeam <version>". The default repository is the Fairbeam release channel.
// --latest=false creates a NEW release without the "latest" mark, so the update feed
// (releases/latest/download/latest.json) does not serve it yet: check the real files, then run
// `gh release edit v<version> -R <repo> --latest`. An existing release keeps its mark either way.
//
// Each platform may be published from its own machine; entries already in latest.json are kept.
// The release page gets the full notes; latest.json gets a short plain-text summary (--summary, else
// the notes' first paragraph without Markdown), because the app shows it in its update dialog.
import { spawnSync, execFileSync } from "node:child_process";
import { createHash } from "node:crypto";
import { closeSync, copyFileSync, existsSync, mkdtempSync, openSync, readFileSync, readSync, rmSync, statSync, writeFileSync } from "node:fs";
import { tmpdir } from "node:os";
import { basename, join, resolve } from "node:path";
import { fileURLToPath } from "node:url";

const PLATFORM_NAMES = {
  "windows-x86_64": "windows-x64-setup.exe",
  "darwin-aarch64": "macos-arm64.app.tar.gz",
  "linux-x86_64": "linux-x64.AppImage",
};

function parseArguments(argv) {
  const options = { repo: "ismailakdag/fairbeam-releases", assets: [], files: [], dryRun: false, latest: true };
  for (let index = 0; index < argv.length; index++) {
    const name = argv[index];
    const value = () => {
      const next = argv[++index];
      if (next === undefined) throw new Error(`${name} needs a value`);
      return next;
    };
    if (name === "--version") options.version = value();
    else if (name === "--notes-file") options.notesFile = value();
    else if (name === "--summary") options.summary = value();
    else if (name === "--repo") options.repo = value();
    else if (name === "--asset") options.assets.push(value());
    else if (name === "--file") options.files.push(value());
    else if (name === "--dry-run") options.dryRun = true;
    else if (name === "--latest" || name === "--latest=true") options.latest = true;
    else if (name === "--latest=false") options.latest = false;
    else throw new Error(`Unknown argument ${name}`);
  }
  if (!/^\d+\.\d+\.\d+(-[0-9A-Za-z.-]+)?$/.test(options.version ?? "")) throw new Error("--version must be semantic, e.g. 0.2.1");
  if (!options.assets.length && !options.files.length && !options.notesFile) throw new Error("Nothing to publish");
  options.prerelease = options.version.includes("-");
  if (options.prerelease && options.latest) throw new Error("Prereleases require --latest=false");
  return options;
}

function gh(args, { allowFailure = false } = {}) {
  const result = spawnSync("gh", args, { encoding: "utf8", maxBuffer: 64 * 1024 * 1024 });
  if (result.error) throw result.error;
  if (result.status !== 0 && !allowFailure) throw new Error(`gh ${args.join(" ")} failed:\n${result.stderr}`);
  return result;
}

/** The update dialog's text: plain, short, and pointing at the full notes on the release page. */
function updateSummary(notes, releaseUrl, max = 400) {
  const plain = (text) => text
    .replace(/\[([^\]]*)\]\([^)]*\)/g, "$1")        // [text](url) -> text
    .replace(/\*\*|__|`/g, "")                        // bold, code
    .replace(/^\s{0,3}(#{1,6}|>|[-*+]|\d+\.)\s+/gm, "") // headings, quotes, list markers
    .replace(/\s+/g, " ").trim();
  const first = plain((notes ?? "").split(/\n\s*\n/).find((p) => plain(p)) ?? "");
  const cut = first.length > max ? `${first.slice(0, first.lastIndexOf(" ", max - 1) > 0 ? first.lastIndexOf(" ", max - 1) : max - 1)}…` : first;
  return [cut, `Full release notes: ${releaseUrl}`].filter(Boolean).join("\n\n");
}

function sha256(path) {
  const digest = createHash("sha256"), chunk = Buffer.allocUnsafe(1024 * 1024);
  const fd = openSync(path, "r");
  try {
    for (;;) {
      const size = readSync(fd, chunk, 0, chunk.length, null);
      if (!size) return digest.digest("hex");
      digest.update(chunk.subarray(0, size));
    }
  } finally { closeSync(fd); }
}

const LINUX_SOURCES = "fairbeam-linux-x86_64-sources-1.tar";
function verifyLinux(app, sources) {
  execFileSync("python3", ["scripts/check-linux-appimage.py", "--artifact", app], { stdio: "inherit" });
  execFileSync("python3", ["scripts/linux-corresponding-source.py", "--verify", sources], { stdio: "inherit" });
}

/** Dependencies can be replaced by offline checks; command-line publication uses the real tools. */
export function publishRelease(argv, {
  runGh = gh,
  checkLinux = verifyLinux,
  checkLicenses = () => execFileSync(process.execPath, ["scripts/third-party-licenses.mjs", "--check"], { stdio: "inherit" }),
  log = console.log,
} = {}) {
  const options = parseArguments(argv);
  if (options.version !== JSON.parse(readFileSync("package.json", "utf8")).version) throw new Error("Release version must match the third-party notices version in package.json");
  checkLicenses();
  const tag = `v${options.version}`;
  const downloadBase = `https://github.com/${options.repo}/releases/download/${tag}`;
  const stage = mkdtempSync(join(tmpdir(), "fairbeam-release-"));
  try {
    const notes = options.notesFile ? readFileSync(options.notesFile, "utf8").trim() : undefined;
    const exists = runGh(["release", "view", tag, "-R", options.repo, "--json", "tagName"], { allowFailure: true }).status === 0;

    const releaseUrl = `https://github.com/${options.repo}/releases/tag/${tag}`;
    const summary = options.summary ?? (notes !== undefined ? updateSummary(notes, releaseUrl) : undefined);
    let manifest = { version: options.version, notes: summary ?? "", pub_date: new Date().toISOString(), platforms: {} };
    let checksums = new Map();
    if (exists) {
      const fetched = runGh(["release", "download", tag, "-R", options.repo, "-p", "latest.json", "-p", "SHA256SUMS.txt", "-D", stage], { allowFailure: true });
      if (fetched.status !== 0 && !/no assets match/i.test(fetched.stderr)) throw new Error(fetched.stderr);
      if (existsSync(join(stage, "latest.json"))) {
        const previous = JSON.parse(readFileSync(join(stage, "latest.json"), "utf8"));
        if (previous.version !== options.version) throw new Error(`Release ${tag} carries manifest version ${previous.version}`);
        manifest = { ...previous, notes: summary ?? previous.notes, pub_date: new Date().toISOString() };
      }
      if (existsSync(join(stage, "SHA256SUMS.txt"))) {
        for (const line of readFileSync(join(stage, "SHA256SUMS.txt"), "utf8").split(/\r?\n/)) {
          const match = /^([0-9a-f]{64}) {2}(.+)$/.exec(line.trim());
          if (match) checksums.set(match[2], match[1]);
        }
      }
    }

    const notices = "THIRD-PARTY-NOTICES.md";
    copyFileSync(notices, join(stage, notices));
    checksums.set(notices, sha256(notices));
    const uploads = [join(stage, notices)];
    let linuxApp;
    const names = new Set([notices, "latest.json", "SHA256SUMS.txt", "notes.md"].map(n => n.toLowerCase()));
    function reserve(name) {
      if (!/^[a-z0-9][a-z0-9._+-]*$/i.test(name) || names.has(name.toLowerCase())) {
        throw new Error(`Invalid or duplicate upload name: ${name}`);
      }
      names.add(name.toLowerCase());
    }
    for (const entry of options.assets) {
      const split = entry.indexOf("=");
      const platform = entry.slice(0, split), source = entry.slice(split + 1);
      if (split < 1 || !PLATFORM_NAMES[platform]) throw new Error(`Unknown updater platform in ${entry}; expected one of ${Object.keys(PLATFORM_NAMES).join(", ")}`);
      if (!existsSync(`${source}.sig`)) throw new Error(`Missing signature ${source}.sig; build with the updater key (docs/RELEASES.md)`);
      const published = `fairbeam_${options.version}_${PLATFORM_NAMES[platform]}`;
      reserve(published);
      reserve(`${published}.sig`);
      copyFileSync(source, join(stage, published));
      copyFileSync(`${source}.sig`, join(stage, `${published}.sig`));
      if (platform === "linux-x86_64") linuxApp = join(stage, published);
      const signature = readFileSync(join(stage, `${published}.sig`), "utf8").trim();
      if (!signature) throw new Error(`Empty signature: ${source}.sig`);
      manifest.platforms[platform] = { signature, url: `${downloadBase}/${published}` };
      uploads.push(join(stage, published), join(stage, `${published}.sig`));
      checksums.set(published, sha256(join(stage, published)));
    }
    for (const entry of options.files) {
      const split = entry.lastIndexOf("=");
      const source = split > 1 ? entry.slice(0, split) : entry;
      const published = split > 1 ? entry.slice(split + 1) : basename(entry);
      reserve(published);
      if (/\.AppImage(?:\.sig)?$/i.test(published)) throw new Error("Use --asset linux-x86_64 for AppImages");
      if (!statSync(source).isFile()) throw new Error(`Not a file: ${source}`);
      copyFileSync(source, join(stage, published));
      uploads.push(join(stage, published));
      checksums.set(published, sha256(join(stage, published)));
    }
    if (linuxApp) {
      const sources = join(stage, LINUX_SOURCES);
      if (!uploads.includes(sources)) throw new Error(`Linux publication requires --file ${LINUX_SOURCES}`);
      checkLinux(linuxApp, sources);
    }

    writeFileSync(join(stage, "latest.json"), `${JSON.stringify(manifest, null, 2)}\n`);
    const sums = [...checksums].sort(([a], [b]) => a.localeCompare(b)).map(([name, hash]) => `${hash}  ${name}`).join("\n");
    writeFileSync(join(stage, "SHA256SUMS.txt"), `${sums}\n`);
    uploads.push(join(stage, "latest.json"), join(stage, "SHA256SUMS.txt"));

    const plan = { repo: options.repo, tag, exists, latest: exists ? "unchanged" : options.latest, prerelease: options.prerelease, platforms: Object.keys(manifest.platforms), update_notes: manifest.notes, uploads: uploads.map(path => basename(path)) };
    log(JSON.stringify(plan, null, 2));
    if (options.dryRun) return plan;

    if (!exists) {
      const notesPath = join(stage, "notes.md");
      writeFileSync(notesPath, notes ?? `Fairbeam ${options.version}`);
      runGh(["release", "create", tag, "-R", options.repo, "--title", `Fairbeam ${options.version}`, "--notes-file", notesPath, options.latest ? "--latest" : "--latest=false",
        ...(options.prerelease ? ["--prerelease", "--draft"] : [])]);
    } else if (notes !== undefined) {
      runGh(["release", "edit", tag, "-R", options.repo, "--notes-file", options.notesFile]);
    }
    runGh(["release", "upload", tag, "-R", options.repo, "--clobber", ...uploads]);
    if (!exists && options.prerelease) {
      runGh(["release", "edit", tag, "-R", options.repo, "--draft=false", "--prerelease", "--latest=false"]);
    }
    log(`Published ${downloadBase.replace("/download/", "/tag/")}`);
    return plan;
  } finally {
    rmSync(stage, { recursive: true, force: true });
  }
}

if (process.argv[1] && resolve(process.argv[1]) === fileURLToPath(import.meta.url)) {
  publishRelease(process.argv.slice(2));
}
