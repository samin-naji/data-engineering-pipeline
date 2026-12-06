import argparse
from pathlib import Path
from collections import Counter
from src.parsers import parse_document
from src.extractors import extract

def main():
    parser = argparse.ArgumentParser(description='Assessment baseline: parsing and extraction only')
    parser.add_argument('corpus', type=Path)
    parser.add_argument('--ocr', action='store_true', help='OCR textless PDF pages using Tesseract fas+eng')
    args = parser.parse_args()
    if not args.corpus.is_dir(): parser.error('corpus must be a directory')
    totals = Counter()
    relation_total = 0
    for path in sorted(args.corpus.iterdir()):
        if not path.is_file(): continue
        doc = parse_document(path, ocr=args.ocr)
        mentions, relations = extract(doc)
        counts = Counter(m.type for m in mentions)
        totals.update(counts)
        relation_total += len(relations)
        print(f'{path.name}: segments={len(doc.segments)} candidates={dict(counts)} relations={len(relations)}')
        for warning in doc.warnings: print(f'  WARNING: {warning}')
    print('Total candidate mentions:', dict(totals))
    print('Total candidate relationships:', relation_total)

if __name__ == '__main__': main()
