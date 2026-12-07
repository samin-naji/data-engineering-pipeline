SELECT o.organization_id,o.canonical_name,o.national_id,a.original_name,a.normalized_name
FROM organization_directory o JOIN organization_aliases a USING(organization_id)
ORDER BY o.organization_id,a.original_name;
