import sqlite3
from contextlib import closing
from pathlib import Path
from query import QUERY_DIR, run_query


def test_queries(tmp_path):
    db = tmp_path / 'fixture.db'
    schema = Path(__file__).resolve().parents[1] / 'src' / 'schema.sql'
    with closing(sqlite3.connect(db)) as c:
        c.executescript(schema.read_text(encoding='utf-8'))
        c.executescript('''
        INSERT INTO entities VALUES (1,'person','P'),(2,'organization','A'),(3,'organization','B'),(4,'person','Q');
        INSERT INTO people VALUES (1,NULL),(4,NULL);
        INSERT INTO organizations VALUES (2,NULL),(3,NULL);
        INSERT INTO roles VALUES (1,'director'),(2,'other');
        INSERT INTO relation_types VALUES (1,'appointment');
        INSERT INTO relationships VALUES (1,1,2,1,1,NULL),(2,1,2,2,1,NULL),(3,1,3,1,1,NULL),(4,4,2,1,1,NULL);
        INSERT INTO documents VALUES (1,'empty.pdf','x');
        ''')
    for path in QUERY_DIR.glob('*.sql'):
        cols, rows = run_query(db,path)
        assert cols
    assert run_query(db, QUERY_DIR/'01_people_multiple_organizations.sql')[1] == [(1,'P',2)]
    assert run_query(db, QUERY_DIR/'08_document_coverage.sql')[1] == [('empty.pdf',0,0)]
