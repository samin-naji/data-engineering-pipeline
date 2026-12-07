SELECT d.filename,m.location,m.raw_text,v.jalali_date FROM dates v JOIN mentions m USING(mention_id) JOIN documents d USING(document_id)
ORDER BY d.filename,v.jalali_date,m.location;
