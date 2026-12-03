"""Explicit, repeatable JSON -> SQLite migration; source files are preserved."""
import argparse
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'src'))
from storage import Store

if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('--database', default='data/triage.db')
    parser.add_argument('--team', required=True)
    parser.add_argument('--data-dir', default='data')
    args = parser.parse_args()
    print(Store(args.database).import_json(args.team, args.data_dir))
