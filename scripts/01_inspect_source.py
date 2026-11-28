import argparse, hashlib, json
from pathlib import Path

def main():
    p=argparse.ArgumentParser(description='Inspect XLSX/CSV without guessing header names')
    p.add_argument('path'); args=p.parse_args()
    path=Path(args.path)
    print('FILE:',path.name, 'SHA256:', hashlib.sha256(path.read_bytes()).hexdigest())
    if path.suffix.lower()=='.csv':
        import csv
        with path.open(encoding='utf-8-sig', newline='') as f:
            reader=csv.DictReader(f)
            print('FIELDS:',json.dumps(reader.fieldnames,ensure_ascii=False))
            for i,row in zip(range(3),reader): print('EXAMPLE:',json.dumps(row,ensure_ascii=False))
    else:
        import openpyxl
        wb=openpyxl.load_workbook(path,read_only=True,data_only=True)
        for s in wb:
            print('SHEET:',s.title,'ROWS:',s.max_row,'COLUMNS:',s.max_column)
            for i,row in zip(range(3),s.values): print('ROW:',repr(row[:30]))
if __name__=='__main__': main()
