"""Lossless serialization of extractor output (not a copy of the binary source)."""
import json
from dataclasses import asdict
from pathlib import Path
import hashlib
import tempfile
import os


def atomic_json(path, value):
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    fd, temp = tempfile.mkstemp(dir=path.parent, suffix='.tmp')
    try:
        with os.fdopen(fd, 'w', encoding='utf-8', newline='\n') as f:
            json.dump(value, f, ensure_ascii=False, indent=2)
            f.write('\n')
        os.replace(temp, path)
    finally:
        Path(temp).unlink(missing_ok=True)


def record(document, mentions, relations, source):
    value = asdict(document)
    value.update(schema_version=1, sha256=hashlib.sha256(Path(source).read_bytes()).hexdigest(),
                 mentions=[asdict(m) for m in mentions], relations=[asdict(r) for r in relations])
    validate(value)
    return value


def validate(value):
    if value['schema_version'] != 1:
        raise ValueError('Unsupported raw schema')
    segments = {s['location']: s['text'] for s in value['segments']}
    if len(segments) != len(value['segments']):
        raise ValueError('Duplicate segment location')
    ids = set()
    for m in value['mentions']:
        text = segments[m['location']]
        if m['doc'] != value['filename'] or m['id'] in ids or not (0 <= m['start'] < m['end'] <= len(text)) or text[m['start']:m['end']] != m['text']:
            raise ValueError(f'Invalid mention provenance: {m["id"]}')
        ids.add(m['id'])
    for r in value['relations']:
        if not {r['subject_id'], r['object_id'], r['role_id']} <= ids:
            raise ValueError('Dangling relation reference')
        text = segments[r['location']]
        if not (0 <= r['start'] < r['end'] <= len(text)) or text[r['start']:r['end']] != r['evidence']:
            raise ValueError('Invalid relation evidence')
        if not set(r.get('sources', [])) <= segments.keys():
            raise ValueError('Unknown relation source segment')


def save_snapshot(folder, records):
    folder = Path(folder)
    folder.mkdir(parents=True, exist_ok=True)
    names = []
    for value in records:
        name = value['filename'] + '.json'
        if Path(name).name != name or name in names:
            raise ValueError('Invalid or duplicate document name')
        validate(value)
        atomic_json(folder / name, value)
        names.append(name)
    # Manifest defines the current snapshot; unrelated/stale files are never imported.
    atomic_json(folder / '_manifest.json', {'schema_version': 1, 'files': sorted(names)})


def load_snapshot(folder):
    folder = Path(folder)
    manifest = json.loads((folder / '_manifest.json').read_text(encoding='utf-8'))
    if manifest['schema_version'] != 1 or len(set(manifest['files'])) != len(manifest['files']):
        raise ValueError('Invalid manifest')
    for name in manifest['files']:
        if Path(name).name != name or name == '_manifest.json':
            raise ValueError('Invalid manifest filename')
        value = json.loads((folder / name).read_text(encoding='utf-8'))
        if value['filename'] + '.json' != name:
            raise ValueError('Document filename mismatch')
        validate(value)
        yield value
