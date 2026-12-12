import assert from 'node:assert/strict';
import {execFileSync} from 'node:child_process';
import {mkdtempSync, writeFileSync, readFileSync, rmSync} from 'node:fs';
import {tmpdir} from 'node:os';
import {join, resolve} from 'node:path';
import {classify, planPullRequest, verifiedMergeReuse, hasFullQualification, hasDocsQualification} from './ci-scope.mjs';
for (const files of [['README.md'],['docs/BUNDLE.md','docs/tr/BUNDLE.md'],['landing/index.html'],['examples/drawings/dipole.svg']]) assert.deepEqual(classify(files),{full:false,native:false});
for (const file of ['src/designer/runResults.ts','api/ping.js','public/projects/index.json','design-system/tokens.css']) assert.deepEqual(classify([file]),{full:true,native:true});
for (const file of ['python/fairbeam/server.py','src-tauri/src/lib.rs','package-lock.json','scripts/check-ci-scope.mjs','.github/workflows/ci.yml','new-unknown-folder/input.dat']) assert.deepEqual(classify([file]),{full:true,native:true});
assert.deepEqual(classify([]),{full:true,native:true});
assert.deepEqual(classify(['docs/BUNDLE.md','python/fairbeam/server.py']),{full:true,native:true});
assert.deepEqual(planPullRequest(['src/main.tsx'],true),{full:false,native:false,docs:false,deferred:true,reuse:false});
assert.deepEqual(planPullRequest(['src/main.tsx'],false),{full:true,native:true,docs:false,deferred:false,reuse:false});
assert.equal(planPullRequest(['src/main.tsx'],undefined).full,true);
assert.deepEqual(planPullRequest(['docs/CI.md'],true),{full:false,native:false,docs:true,deferred:false,reuse:false});
for (const file of ['.github/workflows/ci.yml','scripts/ci-scope.mjs','scripts/check-ci-web.mjs','scripts/check-ci-web-plan.mjs']) {
  assert.equal(planPullRequest([file],true).full,true,'CI policy must qualify even in a draft');
}
const successJobs = ['plan','web','windows','gate'].map(name=>({name,status:'completed',conclusion:'success'}));
const evidenceRequest = ({event='pull_request',sha='reviewed',jobs=successJobs,run={},ok=true,total=jobs.length}={}) => async url => ({ok,json:async()=>url.includes('/jobs?')
  ? {jobs,total_count:total} : {workflow_runs:url.includes(`event=${event}&`) ? [{id:17,event,head_sha:sha,conclusion:'success',...run}] : []}});
assert.equal(await hasFullQualification('reviewed','test/repo','fixture',evidenceRequest()),true);
assert.equal(await hasFullQualification('reviewed','test/repo','fixture',evidenceRequest({event:'workflow_dispatch'})),true);
for (const conclusion of ['skipped','cancelled','failure',null]) {
  const jobs=successJobs.map(j=>j.name==='windows'?{...j,conclusion}:j);
  assert.equal(await hasFullQualification('reviewed','test/repo','fixture',evidenceRequest({jobs})),false,'green draft/partial run cannot qualify');
}
assert.equal(await hasFullQualification('reviewed','test/repo','fixture',evidenceRequest({sha:'other'})),false);
assert.equal(await hasFullQualification('reviewed','test/repo','fixture',evidenceRequest({ok:false})),false);
assert.equal(await hasFullQualification('reviewed','test/repo','fixture',evidenceRequest({jobs:[...successJobs,successJobs[2]]})),false);
assert.equal(await hasFullQualification('reviewed','test/repo','fixture',evidenceRequest({total:101})),false);
assert.equal(await hasFullQualification('reviewed','test/repo','fixture',async()=>{throw new Error('offline')}),false);
assert.equal(await hasFullQualification('reviewed','test/repo','',async()=>{throw new Error('must not request')}),false);
const head = 'a'.repeat(40);
const docsProof = {number:453,base:'b'.repeat(40),tree:'c'.repeat(40)};
const run = {status:'completed',path:'.github/workflows/ci.yml',
  pull_requests:[{number:453,head:{sha:head},base:{sha:docsProof.base}}]};
const steps = [`Verify docs PR 453 base ${docsProof.base} tree ${docsProof.tree}`,'Documentation and website build']
  .map(name=>({name,status:'completed',conclusion:'success'}));
const docsJobs = (webSteps=steps) => successJobs.map(j=>j.name==='windows' ? {...j,conclusion:'skipped'} :
  j.name==='web' ? {...j,steps:webSteps} : j);
const docsRequest = (overrides={}) => evidenceRequest({sha:head,jobs:docsJobs(),run,...overrides});
const qualifiesDocs = (proof=docsProof, overrides={}) => hasDocsQualification(head,'test/repo','fixture',proof,docsRequest(overrides));
assert.equal(await qualifiesDocs(),true);
for (const name of ['plan','web','gate','windows']) {
  for (const field of [{status:'in_progress'},{conclusion:'cancelled'},{conclusion:'failure'}]) {
    const jobs=docsJobs().map(job=>job.name===name ? {...job,...field} : job);
    assert.equal(await qualifiesDocs(docsProof,{jobs}),false);
  }
}
assert.equal(await qualifiesDocs(docsProof,{jobs:[...docsJobs(),docsJobs()[1]]}),false,'ambiguous web job');
assert.equal(await qualifiesDocs({base:docsProof.base,tree:docsProof.tree}),true,'merge uses checked base and tree');
assert.equal(await qualifiesDocs(docsProof,{run:{...run,pull_requests:[]}}),true,'fork PR with verified checkout');
for (const change of [{number:454},{base:head},{tree:head}]) assert.equal(await qualifiesDocs({...docsProof,...change}),false);
for (const change of [{sha:'other'},{ok:false},{total:5},{jobs:successJobs},{event:'workflow_dispatch'},
  {run:{...run,path:'other.yml'}},{run:{...run,pull_requests:[{...run.pull_requests[0],base:{sha:head}}]}}]) {
  assert.equal(await qualifiesDocs(docsProof,change),false);
}
for (const invalid of [[],[steps[0]],[steps[1]],[...steps,steps[0]],[...steps,steps[1]],
  [{...steps[0],conclusion:'skipped'},steps[1]],[steps[0],{...steps[1],conclusion:'failure'}]]) {
  assert.equal(await qualifiesDocs(docsProof,{jobs:docsJobs(invalid)}),false,'require both verified docs steps');
}
assert.equal(await hasFullQualification(head,'test/repo','fixture',docsRequest()),false,'docs cannot qualify application code');
assert.equal(await hasDocsQualification(head,'test/repo','',docsProof,docsRequest()),false);
const {scripts} = JSON.parse(readFileSync(new URL('../package.json', import.meta.url),'utf8'));
for (const build of ['build','build:site']) assert.match(scripts[build],/^npm run typecheck\s*&&/,'both web builds must typecheck');
const git = ({parents='merge base reviewed', same=true}={}) => args => args[0]==='rev-list' ? parents : args[1]==='merge^{tree}' || same ? 'tree' : 'changed';
assert.equal(await verifiedMergeReuse('merge',git(),async sha=>sha==='reviewed'),true);
assert.equal(await verifiedMergeReuse('merge',git({same:false}),async()=>true),false);
assert.equal(await verifiedMergeReuse('merge',git(),async()=>false),false);
assert.equal(await verifiedMergeReuse('merge',git({parents:'direct parent'}),async()=>true),false);
assert.equal(await verifiedMergeReuse('merge',git({parents:'octopus a b c'}),async()=>true),false);
// Exercise actual Git ancestry and the CLI event/output contract without network or credentials.
const fixture = mkdtempSync(join(tmpdir(),'fairbeam-ci-scope-'));
const script = resolve('scripts/ci-scope.mjs');
try {
  const runGit = args => execFileSync('git',args,{cwd:fixture,encoding:'utf8',stdio:['ignore','pipe','pipe']}).trim();
  runGit(['init','-b','main']);
  runGit(['config','user.name','CI fixture']);
  runGit(['config','user.email','ci-fixture@example.invalid']);
  writeFileSync(join(fixture,'README.md'),'base');
  runGit(['add','.']);runGit(['commit','-m','base']);
  const base = runGit(['rev-parse','HEAD']);
  runGit(['checkout','-b','docs']);
  writeFileSync(join(fixture,'README.md'),'updated');
  runGit(['add','.']);runGit(['commit','-m','docs']);
  const docs = runGit(['rev-parse','HEAD']);
  const cli = (kind, event, sha) => {
    const eventPath=join(fixture,'event.json'), output=join(fixture,'output.txt');
    writeFileSync(eventPath,JSON.stringify(event));writeFileSync(output,'');
    execFileSync(process.execPath,[script],{cwd:fixture,env:{...process.env,
      GITHUB_EVENT_NAME:kind,GITHUB_EVENT_PATH:eventPath,GITHUB_OUTPUT:output,
      GITHUB_STEP_SUMMARY:'',GITHUB_TOKEN:'',GITHUB_SHA:sha},stdio:'pipe'});
    return readFileSync(output,'utf8');
  };
  assert.equal(cli('pull_request',{pull_request:{base:{sha:base},head:{sha:docs}}},docs),'full=false\nnative=false\nreuse=false\ndocs=true\ndeferred=false\n');
  assert.equal(cli('push',{before:base},docs),'full=false\nnative=false\nreuse=false\ndocs=true\ndeferred=false\n');
  assert.equal(cli('workflow_dispatch',{},docs),'full=true\nnative=true\nreuse=false\ndocs=false\ndeferred=false\n');
  writeFileSync(join(fixture,'unknown.code'),'code');
  runGit(['add','unknown.code']);runGit(['commit','-m','code']);
  const code=runGit(['rev-parse','HEAD']);
  assert.equal(cli('pull_request',{pull_request:{base:{sha:base},head:{sha:code}}},code),'full=true\nnative=true\nreuse=false\ndocs=false\ndeferred=false\n');
  assert.equal(cli('pull_request',{pull_request:{draft:true,base:{sha:base},head:{sha:code}}},code),'full=false\nnative=false\nreuse=false\ndocs=false\ndeferred=true\n');
  assert.equal(cli('push',{before:docs},code),'full=true\nnative=true\nreuse=false\ndocs=false\ndeferred=false\n');
  runGit(['checkout','-b','rename']);
  runGit(['mv','unknown.code','CONTRIBUTING.md']);
  runGit(['commit','-m','rename']);
  const renamed=runGit(['rev-parse','HEAD']);
  assert.match(cli('pull_request',{pull_request:{base:{sha:code},head:{sha:renamed}}},renamed),/^full=true/);
  assert.match(cli('push',{before:code},renamed),/^full=true/,'moving code into docs still removes code');

  runGit(['checkout','main']);runGit(['merge','--no-ff','docs','-m','merge']);
  const merge=runGit(['rev-parse','HEAD']);
  assert.equal(await verifiedMergeReuse(merge,runGit,async sha=>sha===code),true);
  assert.equal(cli('push',{},merge),'full=true\nnative=true\nreuse=false\ndocs=false\ndeferred=false\n');
  assert.equal(cli('pull_request',{pull_request:{base:{sha:'unavailable'},head:{sha:code}}},code),'full=true\nnative=true\nreuse=false\ndocs=false\ndeferred=false\n');
} finally {
  // Only this freshly created fixture directory is removed.
  rmSync(fixture,{recursive:true,force:true});
}
console.log('CI planning: docs, application, native, mixed/unknown paths and exact successful merge-tree reuse passed');
