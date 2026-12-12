// Conservative CI planning. Unknown files or missing evidence run the full checks.
import {execFileSync} from 'node:child_process';
import {appendFileSync, readFileSync} from 'node:fs';
import {pathToFileURL} from 'node:url';

export function classify(files) {
  const docsOnly = files.length > 0 && files.every(file =>
    /^(docs\/|landing\/|landing-src\/|examples\/drawings\/|examples\/reports\/)/.test(file) ||
    /^(README(?:\.[a-z]+)?\.md|CONTRIBUTING\.md|AI_POLICY\.md|LICENSE|CITATION\.cff)$/.test(file));
  const full = !docsOnly;
  // UI/TS edits can affect the Python geometry contract; keep native qualification for code.
  return {full, native: full};
}

// Drafts are an editing stage, not a qualification receipt. Changes to the CI policy
// itself must exercise the complete pipeline even when the PR is still a draft.
export function planPullRequest(files, draft) {
  const scope = classify(files);
  const policy = files.some(file => file.startsWith('.github/') ||
    /^scripts\/(?:ci-|check-ci-)/.test(file));
  const deferred = draft === true && scope.full && !policy;
  return {full: scope.full && !deferred, native: scope.native && !deferred,
    docs: !scope.full, deferred, reuse: false};
}

// Only documentation PRs can qualify without Windows. The Actions API omits PR
// references on forks, so verify the base and tested tree in the web job too.
function matchesDocsRun(run, web, {base, tree, number}) {
  if (run.status !== 'completed' || run.path !== '.github/workflows/ci.yml' ||
      !Array.isArray(web.steps) || !Array.isArray(run.pull_requests)) return false;
  const builds = web.steps.filter(s => s.name === 'Documentation and website build');
  const checks = web.steps.filter(s => s.name.startsWith('Verify docs PR '));
  if (builds.length !== 1 || checks.length !== 1 ||
      ![builds[0], checks[0]].every(s => s.status === 'completed' && s.conclusion === 'success')) return false;
  const match = /^Verify docs PR ([1-9]\d*) base ([a-f0-9]{40}) tree ([a-f0-9]{40})$/.exec(checks[0].name);
  if (!match || match[2] !== base || match[3] !== tree || (number !== undefined && Number(match[1]) !== number)) return false;
  const refs = run.pull_requests;
  return refs.length === 0 || (refs.length === 1 && refs[0].number === Number(match[1]) &&
    refs[0].base?.sha === base && refs[0].head?.sha === run.head_sha);
}

export async function hasFullQualification(sha, repository, token, request = fetch) {
  return hasQualification(sha, repository, token, request);
}

export async function hasDocsQualification(sha, repository, token, docs, request = fetch) {
  if (!docs?.base || !docs.tree) return false;
  return hasQualification(sha, repository, token, request, docs);
}

async function hasQualification(sha, repository, token, request, docs) {
  if (!token) return false;
  const get = async path => {
    const response = await request(`https://api.github.com/repos/${repository}/${path}`, {
      headers: {Authorization: `Bearer ${token}`, Accept: 'application/vnd.github+json'},
      signal: AbortSignal.timeout(10000),
    });
    if (!response.ok) throw new Error('CI evidence request failed');
    return await response.json();
  };
  try {
    for (const event of docs ? ['pull_request'] : ['pull_request', 'workflow_dispatch']) {
      const data = await get(`actions/workflows/ci.yml/runs?event=${event}&status=success&head_sha=${sha}&per_page=100`);
      for (const run of data.workflow_runs ?? []) {
        if (run.head_sha !== sha || run.event !== event || run.conclusion !== 'success') continue;
        const data = await get(`actions/runs/${run.id}/jobs?filter=latest&per_page=100`);
        if (!Array.isArray(data.jobs) || data.total_count !== data.jobs.length || data.total_count > 100) continue;
        const passed = ['plan', 'web', 'windows', 'gate'].every(name => {
          const jobs = data.jobs.filter(job => job.name === name);
          const expected = docs && name === 'windows' ? 'skipped' : 'success';
          return jobs.length === 1 && jobs[0].status === 'completed' && jobs[0].conclusion === expected;
        });
        if (passed && (!docs || matchesDocsRun(run, data.jobs.find(job => job.name === 'web'), docs))) return true;
      }
    }
  } catch { /* Missing or ambiguous evidence must run the checks, never skip them. */ }
  return false;
}

export async function verifiedMergeReuse(head, git, hasSuccessfulPrRun) {
  const parents = git(['rev-list', '--parents', '-n', '1', head]).trim().split(/\s+/);
  if (parents.length !== 3) return false;
  const tested = parents[2];
  const tree = git(['rev-parse', `${head}^{tree}`]).trim();
  if (tree !== git(['rev-parse', `${tested}^{tree}`]).trim()) return false;
  return await hasSuccessfulPrRun(tested, parents[1], tree);
}

async function run() {
  const git = args => execFileSync('git', args, {encoding:'utf8', maxBuffer:16*1024*1024});
  const changed = (a, b) => git(['diff', '--no-renames', '--name-only', '-z', a, b, '--']).split('\0').filter(Boolean);
  const {GITHUB_REPOSITORY: repo, GITHUB_TOKEN: token} = process.env;
  const event = JSON.parse(readFileSync(process.env.GITHUB_EVENT_PATH, 'utf8'));
  const kind = process.env.GITHUB_EVENT_NAME;
  let result = {full:true, native:true, docs:false, deferred:false, reuse:false, reason:'Manual or unknown event: full qualification'};
  try {
    if (kind === 'pull_request') {
      const pr = event.pull_request;
      const base = git(['merge-base', pr.base.sha, pr.head.sha]).trim();
      const files = changed(base, pr.head.sha);
      result = {...planPullRequest(files, pr.draft), reason:`Pull request: ${files.length} changed paths`};
      if (result.deferred) result.reason += '; draft editing checks only, full qualification deferred until ready or manual dispatch';
      if (result.docs && event.action === 'ready_for_review' && pr.draft === false && Number.isSafeInteger(pr.number)) {
        const tree = git(['rev-parse', `${process.env.GITHUB_SHA}^{tree}`]).trim();
        if (await hasDocsQualification(pr.head.sha, repo, token, {number: pr.number, base: pr.base.sha, tree})) {
          result.reuse = true;
          result.reason = 'Documentation checks already passed on this PR base, head and tree';
        }
      }
    } else if (kind === 'push') {
      const scope = classify(changed(event.before, process.env.GITHUB_SHA));
      const reuse = await verifiedMergeReuse(process.env.GITHUB_SHA, git, (sha, base, tree) =>
        scope.full ? hasFullQualification(sha, repo, token) :
          base === event.before && hasDocsQualification(sha, repo, token, {base, tree}));
      if (reuse) result = {full:false, native:false, reuse:true, reason:'Merge tree matches a successful run for this scope'};
      else result = {...scope, docs: !scope.full, deferred:false, reuse:false,
        reason: scope.full ? 'No identical fully qualified PR/dispatch tree: full qualification' : 'Documentation-only push: web/site qualification'};
    }
  } catch {
    result = {full:true, native:true, docs:false, deferred:false, reuse:false, reason:'Planning evidence unavailable: full qualification'};
  }
  for (const key of ['full','native','reuse','docs','deferred']) appendFileSync(process.env.GITHUB_OUTPUT, `${key}=${result[key] === true}\n`);
  console.log(JSON.stringify(result));
  if (process.env.GITHUB_STEP_SUMMARY) appendFileSync(process.env.GITHUB_STEP_SUMMARY, `### CI plan\n${result.reason}\n\nFull browser/web: ${result.full}; native Python/smoke: ${result.native}; reused checks: ${result.reuse}; deferred draft: ${result.deferred === true}.\n${result.deferred ? '\nThis green draft run is NOT full merge/release qualification. Mark the PR ready or dispatch ci on this branch, wait for success, then merge the frozen SHA.\n' : ''}`);
}
if (process.argv[1] && import.meta.url === pathToFileURL(process.argv[1]).href) await run();
