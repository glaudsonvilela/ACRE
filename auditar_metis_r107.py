import argparse,json,zipfile
from pathlib import Path
from r107_metis import summarize
def main():
    p=argparse.ArgumentParser();p.add_argument('report',type=Path);a=p.parse_args()
    if a.report.suffix=='.zip':
        with zipfile.ZipFile(a.report) as z:
            names=[n for n in z.namelist() if n.endswith('/meduza_decisions.jsonl')]
            if len(names)!=1:raise ValueError('expected one campaign decision log')
            rows=[json.loads(x) for x in z.read(names[0]).splitlines()]
    else:rows=[json.loads(x) for x in a.report.read_text().splitlines()]
    print(json.dumps(summarize(rows),indent=2,allow_nan=False))
if __name__=='__main__':main()
