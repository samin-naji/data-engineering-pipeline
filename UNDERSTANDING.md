# Understanding the Assessment

## Corpus Overview

The corpus contains 20 Persian documents, including 10 PDFs, 8 text files, one DOCX file, and one XLS file containing HTML content. These documents include corporate disclosures, financial reports, official gazette notices, management appointments, board changes, and capital increases. Initial inspection reveals inconsistent Persian spelling, different date and number formats, organisation name variations, and challenges in PDF text extraction.

## Extraction Scope and Approach

I will extract organisations, people, national identifiers, registration numbers, organisational roles, relationships, dates, and financial amounts. These attributes support entity resolution, relationship discovery, and cross-document SQL queries.

Raw extractions will be preserved in JSON with their original text and source locations. Normalisation and deduplication will be performed when building the SQLite database, following Third Normal Form (3NF). I will start with rule-based extraction and regular expressions, using additional NLP techniques if necessary.

## Out of Scope

I will exclude unrelated legal boilerplate, addresses, educational backgrounds, and detailed financial statement analysis. Uncertain relationships and unreadable content will be documented rather than inferred without sufficient evidence.

## Questions Before Starting

1. Should historical organisational roles be preserved separately, or should only the latest known role be considered?
2. When national identifiers are missing, what level of evidence is sufficient to merge entities with similar names?
3. Should scanned documents and unrelated financial reports receive the same extraction priority as documents containing explicit organisational relationships?