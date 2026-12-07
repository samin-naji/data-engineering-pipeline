-- Any recorded person-to-organization connection, not necessarily employment.
SELECT p.person_id, p.canonical_name, COUNT(DISTINCT r.object_id) AS organizations
FROM people_directory p JOIN relationships r ON r.subject_id=p.person_id
JOIN organizations o ON o.organization_id=r.object_id
GROUP BY p.person_id,p.canonical_name
HAVING COUNT(DISTINCT r.object_id)>1
ORDER BY organizations DESC,p.canonical_name,p.person_id;
