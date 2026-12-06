from src.parsers import parse_document

def test_text(tmp_path):
    p = tmp_path / 'sample.txt'
    p.write_bytes('متن\r\nفارسی'.encode())
    assert parse_document(p).segments[0].text == 'متن\r\nفارسی'

def test_html_xls(tmp_path):
    p = tmp_path / 'sample.xls'
    p.write_bytes('<html><meta charset="utf-8"><table><tr><td>فارسی</td></tr></table></html>'.encode())
    assert parse_document(p).segments[0].text == 'فارسی'
