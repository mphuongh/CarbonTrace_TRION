"""Generate plainly labeled review HTML from available output. No fake benchmarks."""
import csv,html,json,sys
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
base=ROOT/'results/onchain' if (ROOT/'results/onchain/reconciliation.csv').exists() else ROOT/'results/offline_demo'
file=base/'reconciliation.csv'
if not file.exists(): raise SystemExit('No reconciliation output found. Run ./run_demo.sh or ape run run_local_replay first.')
with file.open(encoding='utf-8',newline='') as f: rows=list(csv.DictReader(f))
mode='LOCAL EVM receipts decoded by Ape (still educational; validate against primary source)' if 'onchain' in str(base) else 'SYNTHETIC OFFLINE SIMULATION — NOT BLOCKCHAIN RESULTS'
header=''.join(f'<th>{html.escape(k)}</th>' for k in rows[0]) if rows else ''
body=''.join('<tr>'+''.join('<td>'+html.escape(str(v))+'</td>' for v in row.values())+'</tr>' for row in rows)
passed=sum(int(x['passed']) for x in rows)
out=ROOT/'results/report.html'
out.write_text('''<!doctype html><html lang="en"><meta charset="utf-8"><title>CarbonTrace research demo</title>
<style>body{font-family:Arial,sans-serif;max-width:1150px;margin:30px auto;padding:0 20px;color:#19263c}table{border-collapse:collapse;width:100%;font-size:13px}th,td{border:1px solid #ddd;padding:8px;word-break:break-all;text-align:left}th{background:#14283f;color:white}tr:nth-child(even){background:#f1f5f8}aside{border:1px solid #bbb;padding:12px}</style>
<h1>CarbonTrace: reconciliation demonstration</h1><aside><strong>''' + html.escape(mode) + '''</strong><p>Expected matching rows is not evidence of real carbon credit validity, external registry authority, or production safety.</p></aside>
<h2>Reconciliation</h2><p>Rows: '''+str(len(rows))+'''. Passing: '''+str(passed)+'''</p><table><thead><tr>'''+header+'</tr></thead><tbody>'+body+'</tbody></table></html>',encoding='utf-8')
print('Report generated:',out)
