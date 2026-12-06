import argparse
from pathlib import Path
from collections import Counter
from src.parsers import parse_document
from src.extractors import extract

def main():
    parser = argparse.ArgumentParser(description='Assessment baseline: parsing and extraction only')
    parser.add_argument('corpus', type=Path)
    args = parser.parse_args()
    if not args.corpus.is_dir(): parser.error('corpus must be a directory')
    totals = Counter()
    for path in sorted(args.corpus.iterdir()):
        if not path.is_file(): continue
        doc = parse_document(path)
        mentions, relations = extract(doc)
        counts = Counter(m.type for m in mentions)
        totals.update(counts)
        print(f'{path.name}: segments={len(doc.segments)} candidates={dict(counts)} relations={len(relations)}')
        for warning in doc.warnings: print(f'  WARNING: {warning}')
    print('Total candidate mentions:', dict(totals))

if __name__ == '__main__': main()
