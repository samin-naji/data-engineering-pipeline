SELECT d.filename,m.kind,m.location,m.raw_text,q.reason,m.mention_id
FROM review_queue q JOIN mentions m USING(mention_id) JOIN documents d USING(document_id)
ORDER BY d.filename,m.location,m.start_offset,q.reason;
