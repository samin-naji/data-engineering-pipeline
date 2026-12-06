from pathlib import Path
import pymupdf
from docx import Document as WordDocument
from bs4 import BeautifulSoup
from .models import Document, Segment


def parse_document(path: Path) -> Document:
    path = Path(path)
    result = Document(path.name)
    def add(location, text):
        if text.strip():
            result.segments.append(Segment(location, text))
    try:
        match path.suffix.lower():
            case '.txt':
                add('text', path.read_bytes().decode('utf-8-sig'))
            case '.pdf':
                with pymupdf.open(path) as pdf:
                    for i, page in enumerate(pdf, 1):
                        text = page.get_text()
                        add(f'page:{i}', text)
                        if not text.strip():
                            result.warnings.append(f'Page {i}: no extractable text; OCR not implemented')
            case '.docx':
                doc = WordDocument(path)
                for i, para in enumerate(doc.paragraphs, 1):
                    add(f'paragraph:{i}', para.text)
                for t, table in enumerate(doc.tables, 1):
                    for r, row in enumerate(table.rows, 1):
                        for c, cell in enumerate(row.cells, 1):
                            add(f'table:{t}/row:{r}/cell:{c}', cell.text)
            case '.xls' | '.html':
                data = path.read_bytes()
                if b'<html' in data[:4096].lower() or b'<table' in data[:4096].lower() or b'<!doctype html' in data[:4096].lower():
                    soup = BeautifulSoup(data, 'html.parser')
                    for t, table in enumerate(soup.find_all('table'), 1):
                        for r, row in enumerate(table.find_all('tr'), 1):
                            for c, cell in enumerate(row.find_all(['td', 'th'], recursive=False), 1):
                                add(f'table:{t}/row:{r}/cell:{c}', cell.get_text())
                    result.warnings.append('HTML spreadsheet: only table cells parsed')
                else:
                    import xlrd
                    book = xlrd.open_workbook(str(path))
                    for sheet in book.sheets():
                        for r in range(sheet.nrows):
                            for c in range(sheet.ncols):
                                add(f'sheet:{sheet.name}/row:{r+1}/cell:{c+1}', str(sheet.cell_value(r,c)))
                    result.warnings.append('Binary XLS: values converted to strings, not original formatting')
            case _:
                result.warnings.append('Unsupported file format')
    except Exception as exc:
        result.warnings.append(f'{type(exc).__name__}: {exc}')
    if not result.segments:
        result.warnings.append('No text extracted')
    return result
