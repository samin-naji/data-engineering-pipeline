-- Individual observations, never sum across documents or periods indiscriminately.
SELECT d.filename,m.location,m.raw_text,a.amount_rial,m.mention_id
FROM amounts a JOIN mentions m USING(mention_id) JOIN documents d USING(document_id)
ORDER BY d.filename,m.location,m.start_offset;
