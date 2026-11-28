"""SIMULATION ONLY; not an EVM run, gas measurement, or genuine Berkeley replay."""
import csv, json, sys
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]; sys.path.insert(0,str(ROOT/'src'))
from carbontrace.data import save_manifest,write_csv
from carbontrace.reconcile import reconcile
from eth_utils import keccak

input_path=ROOT/'data/samples/synthetic_registry.csv';out=ROOT/'results/offline_demo';out.mkdir(parents=True,exist_ok=True)
report=save_manifest(input_path,out)
with (out/'replay_manifest.csv').open(encoding='utf-8',newline='') as f: rows=list(csv.DictReader(f))
events=[]
for i,row in enumerate(rows):
    # Real Ethereum-compatible keccak ID, NOT SHA3-256
    token_id=int.from_bytes(keccak(text=row['canonical_key']),'big')
    row['token_id']=str(token_id)
    for k,amount,actor in [('issue',int(row['issued']),'issuer'),('retire',int(row['retired']),'holder')]:
        if amount==0:continue
        events.append({'chain_id':'SIMULATED','tx_hash':f'SIMULATED-{i}-{k}', 'log_index':0,'token_id':str(token_id),
                       'kind':k,'amount':amount,'from':'0xUSER' if k=='retire' else '0x0', 'to':'0xUSER' if k=='issue' else '0x0'})
write_csv(out/'simulated_events.csv',events,('chain_id','tx_hash','log_index','token_id','kind','amount','from','to'))
recs=reconcile(rows,events)
write_csv(out/'reconciliation.csv',recs,('token_id','project_id','source_issued','event_issued','source_retired','event_retired','delta_issued','delta_retired','event_outstanding','holder_balance_sum','passed'))
metrics={'MODE':'OFFLINE SYNTHETIC SIMULATION; NOT A BLOCKCHAIN RESULT','source_report':report,'reconciled':len(recs),'passed':sum(int(x['passed']) for x in recs)}
(out/'metrics.json').write_text(json.dumps(metrics,indent=2),encoding='utf-8')
print(json.dumps(metrics,indent=2))
