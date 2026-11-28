import argparse, sys
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'src'))
from carbontrace.data import save_manifest
p=argparse.ArgumentParser();p.add_argument('csv');p.add_argument('--out',default='data/processed');p.add_argument('--max-projects',type=int,default=100)
a=p.parse_args(); print(save_manifest(a.csv,a.out,a.max_projects))
