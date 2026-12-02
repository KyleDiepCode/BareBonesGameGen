import test from 'node:test';
import assert from 'node:assert/strict';
import fs from 'node:fs/promises';
import path from 'node:path';
import os from 'node:os';
import {extractGames,validateExtraction,expandInputs,loadEnvFile,INSTRUCTIONS} from './extractGameplay.mjs';

const env={BAYLEAF_API_KEY:'test-secret',BAYLEAF_MODEL:'openrouter:test-model'};
const source='<html><canvas></canvas><script>let energy=3; function jump(){energy--;}</script></html>';
const answer={fields:{mechanics:[{statement:'Jumping spends energy.',evidence:'function jump(){energy--;}'}],resources:[{statement:'Energy begins at three.',evidence:'let energy=3;'}]},uncertainties:['No win condition found.']};
const response=value=>({ok:true,json:async()=>({id:'test-id',model:env.BAYLEAF_MODEL,usage:{total_tokens:20},choices:[{message:{content:JSON.stringify(value)},finish_reason:'stop'}]})});
async function fixture(t){const root=await fs.mkdtemp(path.join(os.tmpdir(),'gameplay-extraction-'));t.after(()=>fs.rm(root,{recursive:true,force:true}));const game=path.join(root,'game.html');await fs.writeFile(game,source);return {root,game,auditDir:path.join(root,'audits')};}

test('extracts source evidence into evaluator sidecars without executing or editing the game',async t=>{
  const {game,auditDir}=await fixture(t);let calls=0;
  const result=await extractGames([game],{env,auditDir,log:()=>{},fetchImpl:async(url,options)=>{
    calls++;assert.equal(url,'https://api.bayleaf.dev/v1/chat/completions');
    assert.equal(options.headers.Authorization,'Bearer test-secret');
    const body=JSON.parse(options.body);assert.equal(body.model,env.BAYLEAF_MODEL);
    assert.equal(body.messages[0].content,INSTRUCTIONS);
    assert.equal(JSON.parse(body.messages[1].content).htmlSource,source);
    return response(answer);
  }});
  assert.equal(calls,1);assert.equal(result[0].status,'extracted');
  assert.equal(await fs.readFile(game,'utf8'),source);
  const sidecar=JSON.parse(await fs.readFile(result[0].sidecar,'utf8'));
  assert.deepEqual(sidecar.mechanics,['Jumping spends energy.']);
  assert.equal(sidecar.objectives,undefined,'unknown mechanics must be omitted');
  const audit=await fs.readFile(result[0].auditFile,'utf8');assert.doesNotMatch(audit,/test-secret/);
  assert.equal(JSON.parse(audit).evidence.length,2);
  const cached=await extractGames([game],{env,auditDir,log:()=>{},fetchImpl:()=>assert.fail('No repeat request')});
  assert.equal(cached[0].status,'cached');
});

test('supports many paths, directories and wildcard selection; failed extraction does not stop valid files',async t=>{
  const {root,game,auditDir}=await fixture(t);const second=path.join(root,'second.html');await fs.writeFile(second,'<script>win()</script>');
  assert.equal((await expandInputs([root,game,path.join(root,'*.html')])).length,2);
  const result=await extractGames([game,second],{env,auditDir,log:()=>{},fetchImpl:async(_url,options)=>{
    const code=JSON.parse(JSON.parse(options.body).messages[1].content).htmlSource;
    return response(code===source?answer:{fields:{},uncertainties:[]});
  }});
  assert.deepEqual(result.map(item=>item.status),['extracted','failed']);
  await assert.rejects(fs.access(second.replace('.html','.gameplay.json')));
});

test('rejects fabricated evidence, empty claims and arbitrary fields',()=>{
  assert.throws(()=>validateExtraction({fields:{mechanics:[{statement:'Fly',evidence:'missing code'}]},uncertainties:[]},source),/Unsupported evidence/);
  assert.throws(()=>validateExtraction({fields:{},uncertainties:[]},source),/No supported/);
  assert.throws(()=>validateExtraction({fields:{uniqueness:1},uncertainties:[]},source),/unknown gameplay field/);
});

test('preserves manual sidecars unless forced and backs them up on explicit replacement',async t=>{
  const {root,game,auditDir}=await fixture(t),sidecar=game.replace('.html','.gameplay.json');
  await fs.writeFile(sidecar,JSON.stringify({mechanics:'Manual facts'}));
  const preserved=await extractGames([game],{env,auditDir,log:()=>{},fetchImpl:()=>assert.fail('Must not overwrite manual information')});
  assert.equal(preserved[0].status,'manual_sidecar_preserved');
  const result=await extractGames([game],{env,auditDir,force:true,log:()=>{},fetchImpl:async()=>response(answer)});
  assert.equal(result[0].status,'extracted');assert.ok((await fs.readdir(root)).some(name=>name.endsWith('.backup')));
});

test('source changes invalidate the extraction cache, and oversized sources are never truncated',async t=>{
  const {game,auditDir}=await fixture(t);let calls=0;
  const options={env,auditDir,log:()=>{},fetchImpl:async()=>{calls++;return response(answer);}};
  await extractGames([game],options);await fs.appendFile(game,'<!-- changed -->');
  const changed=await extractGames([game],options);assert.equal(changed[0].status,'extracted');assert.equal(calls,2);
  const oversized=await extractGames([game],{...options,force:true,maxSourceBytes:2,fetchImpl:()=>assert.fail('No silently truncated requests')});
  assert.equal(oversized[0].status,'failed');assert.match(oversized[0].error,/never silently truncated/);
});

test('API errors are redacted and never retried or written as gameplay',async t=>{
  const {game,auditDir}=await fixture(t);let calls=0;
  const result=await extractGames([game],{env,auditDir,log:()=>{},fetchImpl:async()=>{calls++;return {ok:false,status:401,json:async()=>({error:{message:'invalid test-secret'}})};}});
  assert.equal(calls,1);assert.equal(result[0].status,'failed');assert.doesNotMatch(JSON.stringify(result),/test-secret/);
  assert.doesNotMatch(await fs.readFile(result[0].auditFile,'utf8'),/test-secret/);
  await assert.rejects(fs.access(game.replace('.html','.gameplay.json')));
});

test('loads project Bayleaf configuration while preserving existing environment settings',async t=>{
  const {root}=await fixture(t),file=path.join(root,'.env');
  await fs.writeFile(file,'BAYLEAF_API_KEY="local-secret"\nBAYLEAF_MODEL=local-model\nOTHER=ignored\n');
  const settings={BAYLEAF_MODEL:'existing-model'};await loadEnvFile(file,settings);
  assert.deepEqual(settings,{BAYLEAF_MODEL:'existing-model',BAYLEAF_API_KEY:'local-secret'});
});

test('invalid model JSON leaves an existing sidecar intact and retains the raw failed response',async t=>{
  const {game,auditDir}=await fixture(t),sidecar=game.replace('.html','.gameplay.json');
  const original=JSON.stringify({mechanics:'Reviewed manual facts'});await fs.writeFile(sidecar,original);
  const result=await extractGames([game],{env,auditDir,force:true,log:()=>{},fetchImpl:async()=>({ok:true,json:async()=>({choices:[{message:{content:'not JSON'},finish_reason:'stop'}]})})});
  assert.equal(result[0].status,'failed');assert.equal(await fs.readFile(sidecar,'utf8'),original);
  const audit=JSON.parse(await fs.readFile(result[0].auditFile,'utf8'));
  assert.equal(audit.status,'failed');assert.equal(audit.raw,'not JSON');
});
