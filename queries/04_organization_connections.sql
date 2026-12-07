SELECT * FROM connection_details WHERE subject_kind='organization' AND object_kind='organization'
ORDER BY subject_name,object_name,event_date,relationship_id;
