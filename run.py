import argparse
from pathlib import Path
from collections import Counter
from src.parsers import parse_document
from src.extractors import extract
from src.storage import record,save_snapshot
from src.database import build_database


def main():
    p=argparse.ArgumentParser(description='Extract documents to raw JSON and build SQLite from the raw snapshot')
    p.add_argument('corpus',type=Path,nargs='?')
    p.add_argument('--ocr',action='store_true')
    p.add_argument('--raw-dir',type=Path,default=Path('raw'))
    p.add_argument('--db',type=Path,default=Path('entities.db'))
    p.add_argument('--from-raw',action='store_true',help='Rebuild SQL without parsing documents')
    args=p.parse_args()
    if args.from_raw:
        if args.corpus or args.ocr: p.error('--from-raw does not take corpus or --ocr')
    else:
        if not args.corpus or not args.corpus.is_dir(): p.error('corpus must be a directory')
        if args.raw_dir.resolve().is_relative_to(args.corpus.resolve()) or args.db.resolve().is_relative_to(args.corpus.resolve()): p.error('Outputs must be outside corpus')
        paths=sorted(x for x in args.corpus.iterdir() if x.is_file() and x.suffix.lower() in {'.pdf','.txt','.docx','.xls','.html'})
        if not paths: p.error('No supported input documents')
        records=[]; totals=Counter(); links=0
        for path in paths:
            doc=parse_document(path,ocr=args.ocr)
            mentions,relations=extract(doc)
            counts=Counter(m.type for m in mentions); totals.update(counts); links+=len(relations)
            records.append(record(doc,mentions,relations,path))
            print(f'{path.name}: segments={len(doc.segments)} candidates={dict(counts)} relations={len(relations)}')
            for warning in doc.warnings: print('  WARNING:',warning)
        save_snapshot(args.raw_dir,records)
        print('Total candidate mentions:',dict(totals)); print('Total candidate relationships:',links)
    print('SQL counts:',build_database(args.raw_dir,args.db))

if __name__=='__main__': main()
