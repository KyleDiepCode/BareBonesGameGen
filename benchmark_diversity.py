"""Run frozen semantic hypotheses separately for both pinned embedding models."""
import argparse
import json
from pathlib import Path
import time
import numpy as np
from diversity import evaluate_games, MODELS
from diversity_fixtures import collections

def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--output',default='evaluations/semantic-benchmark.json')
    parser.add_argument('--device',default='cpu')
    parser.add_argument('--offline',action='store_true')
    parser.add_argument('--cache-dir',default='evaluations/embedding-cache')
    args=parser.parse_args()
    fixtures=collections()
    report={'fixture_version':'toy-games-v1','hypotheses_are_not_guarantees':True,'human_judgment_validation':False,'models':{},'limitations':['Synthetic English descriptions, ten games per collection, one collection for A-G; within-condition variance cannot be estimated for A-G.','H contains three alternate representations of F; key order invariance is guaranteed by formatting, semantic stability is not.','Cosmetic variations use excluded metadata; this does not demonstrate immunity to cosmetic vocabulary inside free text.']}
    started=time.perf_counter()
    for name in MODELS:
        results={}
        for condition,games in fixtures.items():
            try:
                result=evaluate_games(games,model_name=name,detailed=True,device=args.device,cache_dir=args.cache_dir,offline=args.offline)
                results[condition]=result
                print(f'{name} {condition}: {result["normalized_diversity"]:.6f}',flush=True)
            except Exception as error:
                report['models'][name]={'status':'blocked','error':str(error),'completed_conditions':results}
                print(f'{name} blocked: {error}',flush=True)
                break
        else:
            scores={condition:r['normalized_diversity'] for condition,r in results.items()}
            contrasts={f'{a}>{b}':{'observed':scores[a]>scores[b],'difference':scores[a]-scores[b]} for a,b in [('D_minor_mechanics','A_identical'),('D_minor_mechanics','C_cosmetic'),('F_broad','E_same_family'),('F_broad','B_paraphrased'),('G_shared_vocabulary','A_identical')]}
            sensitivity={label:scores[condition]-scores['A_identical'] for label,condition in [('paraphrase','B_paraphrased'),('cosmetic','C_cosmetic'),('mechanical','D_minor_mechanics')]}
            h=np.array([scores[c] for c in ['F_broad','H_key_order','H_sentence_order','H_extra_detail']])
            report['models'][name]={'status':'complete','scores':scores,'conditions':results,'expected_vs_observed':contrasts,'sensitivity':sensitivity,'H_variation':{'range':float(np.ptp(h)),'std':float(np.std(h))},'within_condition_variation_A_to_G':None}
    if all(report['models'].get(name,{}).get('status')=='complete' for name in MODELS):
        keys=list(fixtures)
        a,b=([report['models'][name]['scores'][key] for key in keys] for name in MODELS)
        report['model_agreement']={'pearson_condition_scores':float(np.corrcoef(a,b)[0,1]),'rankings':{name:sorted(report['models'][name]['scores'],key=report['models'][name]['scores'].get) for name in MODELS},'scores_not_combined':True}
    report['elapsed_seconds']=time.perf_counter()-started
    target=Path(args.output);target.parent.mkdir(parents=True,exist_ok=True)
    target.write_text(json.dumps(report,indent=2,allow_nan=False)+'\n',encoding='utf-8')
    # Persist the exact benchmark inputs, not just their descriptions in prose.
    target.with_suffix('.fixtures.json').write_text(json.dumps(fixtures,indent=2)+'\n',encoding='utf-8')
    if any(result['status']=='blocked' for result in report['models'].values()):raise SystemExit(1)

if __name__=='__main__':main()
