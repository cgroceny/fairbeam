// Offline publisher contract checks. Fake assets/signatures are never executed or published.
import assert from "node:assert/strict";
import { createHash } from "node:crypto";
import { existsSync, mkdtempSync, readFileSync, rmSync, writeFileSync } from "node:fs";
import { tmpdir } from "node:os";
import { basename, join, resolve } from "node:path";
import { publishRelease } from "./publish-release.mjs";

const version = "9.9.9";
const sources = "fairbeam-linux-x86_64-sources-1.tar";
const tag = `v${version}`;
const hash = bytes => createHash("sha256").update(bytes).digest("hex");
const published = suffix => `fairbeam_${version}_${suffix}`;
const checksums = bytes => new Map(bytes.toString("utf8").trim().split(/\r?\n/).map(line => {
  const match = /^([0-9a-f]{64}) {2}(.+)$/.exec(line);
  assert.ok(match, `Malformed checksum: ${line}`);
  return [match[2], match[1]];
}));
let count = 0;

function fixture(name, check) {
  const original = process.cwd();
  const directory = mkdtempSync(join(tmpdir(), "fairbeam-publisher-check-"));
  try {
    process.chdir(directory);
    writeFileSync(sources, "source fixture");
    writeFileSync("package.json", JSON.stringify({ version }));
    writeFileSync("THIRD-PARTY-NOTICES.md", `# Fairbeam ${version}\nOffline fixture notices.\n`);
    const asset = (file, signature = `offline-test-signature-for-${file}`) => {
      const bytes = Buffer.from(`OFFLINE fixture bytes: ${file}\n`);
      writeFileSync(file, bytes);
      if (signature !== null) writeFileSync(`${file}.sig`, `${signature}\n`);
      return { file, bytes, signature };
    };
    check({ asset });
    count++;
  } catch (error) {
    error.message = `${name}: ${error.message}`;
    throw error;
  } finally {
    process.chdir(original);
    // The only removed directory is the newly-created fixture under the OS temp directory.
    assert.equal(resolve(directory).startsWith(`${resolve(tmpdir())}\\`) || resolve(directory).startsWith(`${resolve(tmpdir())}/`), true);
    rmSync(directory, { recursive: true, force: true });
  }
}

function remote({ existing = false, files = new Map(), downloadError } = {}) {
  const state = { calls: [], files: new Map(files), latest: "v0.8.5", stages: [], licenseChecks: 0, plans: [] };
  state.dependencies = {
    checkLinux: (image, archive) => {
      assert.ok(existsSync(image));
      assert.equal(readFileSync(archive, "utf8"), "source fixture");
      assert.notEqual(resolve(archive), resolve(sources), "check the staged bytes");
    },
    checkLicenses: () => { state.licenseChecks++; },
    log: value => { if (value.startsWith("{")) state.plans.push(JSON.parse(value)); },
    runGh: (args, options = {}) => {
      state.calls.push([...args]);
      assert.equal(args[0], "release");
      assert.equal(args[2], tag);
      assert.equal(args[args.indexOf("-R") + 1], "ismailakdag/fairbeam-releases");
      const success = { status: 0, stdout: "", stderr: "" };
      if (args[1] === "view") {
        assert.equal(options.allowFailure, true);
        return { ...success, status: existing ? 0 : 1 };
      }
      if (args[1] === "download") {
        assert.equal(options.allowFailure, true);
        const directory = args[args.indexOf("-D") + 1];
        state.stages.push(directory);
        if (downloadError) return { ...success, status: 1, stderr: downloadError };
        for (let i = 0; i < args.length; i++) if (args[i] === "-p" && state.files.has(args[i + 1])) {
          writeFileSync(join(directory, args[i + 1]), state.files.get(args[i + 1]));
        }
        return success;
      }
      if (args[1] === "create" || args[1] === "edit") {
        if (args.includes("--latest")) state.latest = tag;
        state.releaseNotes = readFileSync(args[args.indexOf("--notes-file") + 1], "utf8");
        return success;
      }
      if (args[1] === "upload") {
        assert.ok(args.includes("--clobber"));
        const uploads = args.slice(args.indexOf("--clobber") + 1);
        for (const path of uploads) state.files.set(basename(path), readFileSync(path));
        state.stages.push(resolve(uploads[0], ".."));
        return success;
      }
      throw new Error(`Unexpected offline gh command: ${args[1]}`);
    },
  };
  return state;
}

fixture("new Linux release is non-Latest and uploads raw AppImage", ({ asset }) => {
  const app = asset("Fairbeam test.AppImage"), deb = asset("Fairbeam.deb", null);
  writeFileSync("notes.md", "# Linux preview\n\nInstaller checks are recorded separately.\n");
  const state = remote();
  const plan = publishRelease(["--version", version, "--asset", `linux-x86_64=${app.file}`, "--file", sources,
    "--file", `${deb.file}=${published("linux-amd64.deb")}`, "--notes-file", "notes.md", "--latest=false"], state.dependencies);
  const create = state.calls.find(call => call[1] === "create");
  assert.ok(create.includes("--latest=false"));
  assert.equal(create.includes("--latest"), false);
  assert.equal(state.latest, "v0.8.5");
  assert.equal(plan.latest, false);
  assert.equal(state.licenseChecks, 1);
  const manifest = JSON.parse(state.files.get("latest.json"));
  assert.deepEqual(Object.keys(manifest.platforms), ["linux-x86_64"]);
  assert.equal(manifest.version, version);
  assert.deepEqual(manifest.platforms["linux-x86_64"], {
    signature: app.signature,
    url: `https://github.com/ismailakdag/fairbeam-releases/releases/download/${tag}/${published("linux-x64.AppImage")}`,
  });
  assert.deepEqual(state.files.get(published("linux-x64.AppImage")), app.bytes);
  assert.equal(state.files.get(`${published("linux-x64.AppImage")}.sig`).toString(), `${app.signature}\n`);
  assert.equal([...state.files.keys()].some(name => name.includes("AppImage.tar.gz")), false);
  const sums = checksums(state.files.get("SHA256SUMS.txt"));
  for (const name of [published("linux-x64.AppImage"), published("linux-amd64.deb"), sources, "THIRD-PARTY-NOTICES.md"]) {
    assert.equal(sums.get(name), hash(state.files.get(name)));
  }
  assert.match(manifest.notes, /Full release notes:/);
  assert.equal(state.releaseNotes, "# Linux preview\n\nInstaller checks are recorded separately.");
  assert.ok(state.stages.every(path => !existsSync(path)), "publisher staging is removed after upload");
});

fixture("Linux addition preserves existing Windows and Mac entries and checksums", ({ asset }) => {
  const app = asset("Fairbeam.AppImage");
  const windows = published("windows-x64-setup.exe"), mac = published("macos-arm64.app.tar.gz");
  const prior = { version, notes: "Prior release summary", pub_date: "2026-01-01T00:00:00.000Z", platforms: {
    "windows-x86_64": { url: `https://example.invalid/${windows}`, signature: "retained-windows-signature" },
    "darwin-aarch64": { url: `https://example.invalid/${mac}`, signature: "retained-mac-signature" },
  } };
  const files = new Map([[windows, Buffer.from("previous Windows bytes")], [mac, Buffer.from("previous Mac bytes")],
    [`${mac}.sig`, Buffer.from("retained Mac sidecar")], ["latest.json", Buffer.from(JSON.stringify(prior))]]);
  files.set("SHA256SUMS.txt", Buffer.from([windows, mac].map(name => `${hash(files.get(name))}  ${name}`).join("\n")));
  const state = remote({ existing: true, files });
  const plan = publishRelease(["--version", version, "--asset", `linux-x86_64=${app.file}`, "--file", sources, "--latest=false"], state.dependencies);
  const result = JSON.parse(state.files.get("latest.json"));
  for (const platform of ["windows-x86_64", "darwin-aarch64"]) assert.deepEqual(result.platforms[platform], prior.platforms[platform]);
  for (const name of [windows, mac, `${mac}.sig`]) assert.deepEqual(state.files.get(name), files.get(name));
  const sums = checksums(state.files.get("SHA256SUMS.txt"));
  for (const name of [windows, mac]) assert.equal(sums.get(name), hash(files.get(name)));
  assert.equal(result.notes, prior.notes);
  assert.equal(plan.latest, "unchanged");
  assert.equal(state.latest, "v0.8.5");
  assert.equal(state.calls.some(call => call[1] === "create" || call[1] === "edit"), false);
  assert.ok(state.stages.every(path => !existsSync(path)));
});

fixture("Windows and Mac updater names retain their previous contracts", ({ asset }) => {
  const win = asset("setup.exe"), mac = asset("Fairbeam.app.tar.gz"), state = remote();
  publishRelease(["--version", version, "--asset", `windows-x86_64=${win.file}`,
    "--asset", `darwin-aarch64=${mac.file}`, "--latest=false"], state.dependencies);
  const manifest = JSON.parse(state.files.get("latest.json"));
  for (const [platform, suffix, input] of [["windows-x86_64", "windows-x64-setup.exe", win], ["darwin-aarch64", "macos-arm64.app.tar.gz", mac]]) {
    assert.ok(manifest.platforms[platform].url.endsWith(`/${published(suffix)}`));
    assert.equal(manifest.platforms[platform].signature, input.signature);
    assert.deepEqual(state.files.get(published(suffix)), input.bytes);
  }
});

fixture("dry-run validates and plans without mutation", ({ asset }) => {
  const app = asset("Fairbeam.AppImage"), state = remote({ existing: true });
  const plan = publishRelease(["--version", version, "--asset", `linux-x86_64=${app.file}`, "--file", sources, "--latest=false", "--dry-run"], state.dependencies);
  assert.deepEqual(state.calls.map(call => call[1]), ["view", "download"]);
  assert.equal(state.files.size, 0);
  assert.equal(plan.latest, "unchanged");
  assert.ok(plan.uploads.includes(published("linux-x64.AppImage")));
  assert.ok(state.stages.every(path => !existsSync(path)), "dry-run also removes staging");
});

fixture("incomplete Linux coverage or a staged file collision blocks all writes", ({ asset }) => {
  const app = asset("Fairbeam.AppImage"), state = remote();
  const args = ["--version", version, "--asset", `linux-x86_64=${app.file}`, "--latest=false"];
  assert.throws(() => publishRelease(args, state.dependencies), /requires --file/);
  assert.throws(() => publishRelease([...args, "--file", sources, "--file", sources + "=latest.json"], state.dependencies), /duplicate/);
  assert.throws(() => publishRelease([...args, "--file", sources], {
    ...state.dependencies, checkLinux() { throw new Error("Unreviewed native library"); },
  }), /Unreviewed native/);
  assert.ok(state.calls.every(call => call[1] === "view"));
});

fixture("previews stay unpublished until all files upload, and never become Latest", ({ asset }) => {
  const preview = "9.9.9-preview.1", app = asset("preview.AppImage");
  writeFileSync("package.json", JSON.stringify({ version: preview }));
  const args = ["--version", preview, "--asset", `linux-x86_64=${app.file}`, "--file", sources];
  const commands = [];
  let interrupt = true;
  const deps = { ...remote().dependencies, runGh(cmd) {
    commands.push(cmd);
    if (cmd[1] === "upload" && interrupt) throw new Error("interrupted");
    return {status: cmd[1] === "view" ? 1 : 0};
  }};
  assert.throws(() => publishRelease(args, deps), /require --latest=false/);
  assert.equal(commands.length, 0);
  args.push("--latest=false");
  assert.throws(() => publishRelease(args, deps), /interrupted/);
  assert.equal(commands.at(-1)[1], "upload");
  assert.ok(commands[1].includes("--draft") && commands[1].includes("--prerelease"));
  interrupt = false;
  publishRelease(args, deps);
  assert.deepEqual(commands.at(-1).slice(-3), ["--draft=false", "--prerelease", "--latest=false"]);
});

fixture("missing Linux signature blocks upload", ({ asset }) => {
  const app = asset("unsigned.AppImage", null), state = remote();
  assert.throws(() => publishRelease(["--version", version, "--asset", `linux-x86_64=${app.file}`], state.dependencies), /Missing signature/);
  assert.deepEqual(state.calls.map(call => call[1]), ["view"]);
});

fixture("mismatched remote manifest version blocks upload", ({ asset }) => {
  const app = asset("Fairbeam.AppImage");
  const state = remote({ existing: true, files: new Map([["latest.json", Buffer.from(JSON.stringify({ version: "0.0.1", platforms: {} }))]]) });
  assert.throws(() => publishRelease(["--version", version, "--asset", `linux-x86_64=${app.file}`], state.dependencies), /carries manifest version/);
  assert.deepEqual(state.calls.map(call => call[1]), ["view", "download"]);
  assert.ok(state.stages.every(path => !existsSync(path)));
});

fixture("remote download failure does not overwrite platform data", ({ asset }) => {
  const app = asset("Fairbeam.AppImage"), state = remote({ existing: true, downloadError: "offline simulated download failure" });
  assert.throws(() => publishRelease(["--version", version, "--asset", `linux-x86_64=${app.file}`], state.dependencies), /simulated download failure/);
  assert.deepEqual(state.calls.map(call => call[1]), ["view", "download"]);
});

fixture("version and license checks run before any remote operation", ({ asset }) => {
  const app = asset("Fairbeam.AppImage"), state = remote();
  assert.throws(() => publishRelease(["--version", "0.0.1", "--asset", `linux-x86_64=${app.file}`], state.dependencies), /Release version must match/);
  assert.equal(state.calls.length, 0);
  assert.equal(state.licenseChecks, 0);
  assert.throws(() => publishRelease(["--version", version, "--asset", `linux-x86_64=${app.file}`], {
    ...state.dependencies, checkLicenses: () => { throw new Error("offline license gate failure"); },
  }), /offline license gate failure/);
  assert.equal(state.calls.length, 0);
});

console.log(`Publisher offline checks passed: ${count}; Linux AppImage, Windows/Mac preservation, checksums, Latest unchanged, dry-run and failure gates. No network or publication.`);
