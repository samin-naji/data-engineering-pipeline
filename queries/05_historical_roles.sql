-- Event dates are not necessarily appointment start/end dates.
SELECT * FROM connection_details WHERE subject_kind='person'
ORDER BY subject_name,event_date IS NULL,event_date,relationship_id;
