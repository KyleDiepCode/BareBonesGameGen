// Optional evaluation only: importing/running the generator never loads a model.
import {spawn} from 'node:child_process';
import {fileURLToPath} from 'node:url';
import path from 'node:path';
import {existsSync} from 'node:fs';
const localPython=fileURLToPath(new URL(process.platform==='win32'?'.venv/Scripts/python.exe':'.venv/bin/python',import.meta.url));
const command=process.env.DIVERSITY_PYTHON || (existsSync(localPython)?localPython:process.platform==='win32'?'python':'python3');
export function evaluateGameDiversity(games,{model='gamespace',detailed=false,device='cpu',cacheDir='evaluations/embedding-cache'}={}) {
  if(!Array.isArray(games)||games.length<2) return Promise.reject(new Error('At least two games are required.'));
  return new Promise((resolve,reject)=>{
    const args=[fileURLToPath(new URL('diversity.py',import.meta.url)),'--collection','-','--model',model,'--device',device,'--cache-dir',cacheDir,...(detailed?['--detailed']:[])];
    const child=spawn(command,args,{stdio:['pipe','pipe','pipe'],shell:false});
    let output='',errors='';
    child.stdout.on('data',data=>{output+=data;});
    child.stderr.on('data',data=>{errors=(errors+data).slice(-20000);});
    child.on('error',reject);child.stdin.on('error',()=>{});
    child.on('exit',code=>{if(code!==0){reject(new Error(`Diversity evaluation failed: ${errors}`));return;}try{resolve(JSON.parse(output));}catch(error){reject(error);}});
    child.stdin.end(JSON.stringify(games));
  });
}
if(process.argv[1]&&path.resolve(process.argv[1])===fileURLToPath(import.meta.url)) {
const script=process.argv[2]==='--test'?'test_diversity.py':process.argv[2]==='--benchmark'?'benchmark_diversity.py':'diversity.py';
const args=process.argv.slice(script==='diversity.py'?2:3);
const child=spawn(command,[fileURLToPath(new URL(script,import.meta.url)),...args],{stdio:'inherit',shell:false});
child.on('error',error=>{console.error(`Cannot run Python (${command}): ${error.message}. Set DIVERSITY_PYTHON to your environment's python executable and install requirements-diversity.txt.`);process.exitCode=1;});
child.on('exit',code=>{process.exitCode=code??1;});
}
