"""Local PostgreSQL audited registry. Set DATABASE_URL; real DB operations required."""
from __future__ import annotations
import argparse,csv,json,os,time
from pathlib import Path
import psycopg
ROOT=Path(__file__).resolve().parents[1]

def main():
    p=argparse.ArgumentParser();p.add_argument('--input',default=str(ROOT/'data/processed/replay_manifest.csv'));a=p.parse_args()
    url=os.environ.get('DATABASE_URL')
    if not url: raise SystemExit('Set DATABASE_URL (local PostgreSQL only). See README.')
    with open(a.input,encoding='utf-8',newline='') as f: records=list(csv.DictReader(f))
    result=[]
    with psycopg.connect(url) as conn:
        conn.execute((ROOT/'baseline/schema.sql').read_text())
        # benchmark each project from a fresh dataset to avoid prior-state contamination
        for r in records:
            project_id=r['canonical_key']; issued=int(r['issued']); retired=int(r['retired']);
            start=time.perf_counter_ns()
            with conn.transaction():
                conn.execute('INSERT INTO project (id,quota) VALUES (%s,%s) ON CONFLICT DO NOTHING',(project_id,issued))
                # atomic conditional increment + append-only record; both commit or roll back
                updated=conn.execute('UPDATE project SET issued=issued+%s WHERE id=%s AND issued+%s<=quota RETURNING issued',(issued,project_id,issued)).fetchone()
                if updated is None: raise ValueError(f'over quota / repeated baseline operation: {project_id}')
                conn.execute('INSERT INTO audit_log(operation_id,project_id,actor,action,amount) VALUES (%s,%s,%s,%s,%s)',(r['mint_key'],project_id,'authorized_issuer','issue',issued))
                if retired:
                    updated=conn.execute('UPDATE project SET retired=retired+%s WHERE id=%s AND retired+%s<=issued RETURNING retired',(retired,project_id,retired)).fetchone()
                    if updated is None: raise ValueError('over-retire')
                    conn.execute('INSERT INTO audit_log(operation_id,project_id,actor,action,amount) VALUES (%s,%s,%s,%s,%s)',(r['retire_key'],project_id,'authorized_holder','retire',retired))
            result.append({'project_id':project_id,'latency_ms':(time.perf_counter_ns()-start)/1e6,'issued':issued,'retired':retired})
    dest=ROOT/'results/baseline';dest.mkdir(exist_ok=True,parents=True)
    with (dest/'operations.csv').open('w',newline='',encoding='utf-8') as f:
        w=csv.DictWriter(f,fieldnames=['project_id','latency_ms','issued','retired']);w.writeheader();w.writerows(result)
    print('POSTGRESQL baseline finished:',len(result),'operations')
if __name__=='__main__':main()
