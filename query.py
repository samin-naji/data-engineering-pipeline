"""Run bundled read-only queries and export UTF-8 CSV files."""
import argparse
import csv
import sqlite3
from contextlib import closing
from pathlib import Path

QUERY_DIR = Path(__file__).resolve().parent / 'queries'


def run_query(db, sql_path):
    uri = Path(db).resolve().as_uri() + '?mode=ro'
    with closing(sqlite3.connect(uri, uri=True)) as conn:
        conn.execute('PRAGMA query_only=ON')
        cur = conn.execute(Path(sql_path).read_text(encoding='utf-8'))
        return [col[0] for col in cur.description], cur.fetchall()


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('--db', type=Path, default=Path('entities.db'))
    p.add_argument('--out', type=Path, default=Path('query_results'))
    p.add_argument('--query', choices=['all'] + [x.stem for x in sorted(QUERY_DIR.glob('*.sql'))], default='all')
    args = p.parse_args()
    if not args.db.is_file():
        p.error('Database not found; run run.py first')
    args.out.mkdir(parents=True, exist_ok=True)
    for path in sorted(QUERY_DIR.glob('*.sql')):
        if args.query not in ('all', path.stem):
            continue
        columns, rows = run_query(args.db, path)
        with (args.out / (path.stem + '.csv')).open('w', encoding='utf-8-sig', newline='') as f:
            writer = csv.writer(f)
            writer.writerow(columns)
            writer.writerows(rows)
        print(f'{path.stem}: {len(rows)} rows')


if __name__ == '__main__':
    main()
