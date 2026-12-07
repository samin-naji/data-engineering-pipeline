SELECT c.relationship_id,c.subject_name,c.object_name,c.relation_type,c.role,c.event_date,
 d.filename,s.location,s.evidence,s.start_offset,s.end_offset
FROM connection_details c JOIN relation_sources s USING(relationship_id)
JOIN mentions m ON m.mention_id=s.subject_mention_id JOIN documents d USING(document_id)
ORDER BY c.relationship_id,s.source_id;
