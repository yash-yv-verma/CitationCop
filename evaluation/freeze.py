"""Freeze code/prompt hashes before evaluating a locked test set."""
import argparse,json
from pathlib import Path
from .common import config_hashes
from citationcop.storage import now

def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--output',required=True);a=p.parse_args()
    out=Path(a.output)
    if out.exists():raise SystemExit('Refusing to overwrite an existing frozen manifest. Create a new explicitly versioned file.')
    out.parent.mkdir(parents=True,exist_ok=True);out.write_text(json.dumps({'created':now(),'hashes':config_hashes()},indent=2))
    print('Frozen manifest written. Also record model, dataset, split, thresholds and analysis choices in your preregistered plan.')
if __name__=='__main__':main()
