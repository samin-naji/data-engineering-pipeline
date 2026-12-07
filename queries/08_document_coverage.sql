WITH mc AS (SELECT document_id,COUNT(*) AS mentions FROM mentions GROUP BY document_id),
 rc AS (SELECT m.document_id,COUNT(DISTINCT s.relationship_id) AS relationships FROM relation_sources s JOIN mentions m ON m.mention_id=s.subject_mention_id GROUP BY m.document_id)
SELECT d.filename,COALESCE(mc.mentions,0) AS mentions,COALESCE(rc.relationships,0) AS relationships
FROM documents d LEFT JOIN mc USING(document_id) LEFT JOIN rc USING(document_id) ORDER BY d.filename;
