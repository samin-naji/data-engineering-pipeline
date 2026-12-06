## Baseline Evaluation

### Initial Results

- All four automated tests passed in 1.54 seconds.
- Text was successfully extracted from 19 out of 20 documents (95% document coverage).
- The pipeline extracted 255 candidate entity mentions and 14 candidate relationships.

### Observed Limitations

- PDF extraction suffers from Persian right-to-left text ordering issues.
- No relationships were extracted from PDF, DOCX, or XLS documents.
- The scanned document `doc_08.pdf` requires OCR.
- The HTML-based spreadsheet `doc_03.xls` requires table-aware extraction rather than independent cell processing.
- The current rule-based approach is more effective on structured official gazette text files.

### Decision

Retain the initial implementation as a baseline for comparison. Improve document parsing and entity extraction before proceeding to entity resolution and relational database construction.

The reported candidate counts represent extraction volume, not verified accuracy.

## 2026-12-06 — Table-aware Extraction and OCR

### Problem

The baseline treated table cells independently and failed to extract meaningful relationships from Persian corporate disclosure PDFs. Scanned documents could not be processed.

### Decisions

- Use PyMuPDF's table detection capabilities.
- Preserve original cell values and their source locations.
- Extract financial amounts using column headers and currency context.
- Distinguish appointments, legal board memberships, and representation relationships.
- Implement optional Persian OCR using Tesseract.
- Mark OCR-derived extractions as requiring manual verification.

### Results

| Metric | Baseline | Improved |
|---|---:|---:|
| Candidate mentions (without OCR) | 255 | 598 |
| Candidate relationships | 14 | 42 |
| Automated tests passed | 4 | 8 |
| Documents with extracted text (with OCR) | 19 | 20 |

### Remaining Limitations

Persian PDF text reconstruction is not fully resolved. Some table layouts require additional rules. OCR introduces recognition errors, particularly in numerical identifiers and dates. Historical relationship dates require further extraction and validation.

Candidate counts represent extraction volume rather than verified accuracy. Manual verification against the original documents is still required.

## Native Crash During PDF Table Extraction

### Problem

The pipeline terminated unexpectedly while processing `doc_04.pdf` on Windows.

### Investigation

- All eight automated tests passed.
- Native PDF text extraction worked successfully.
- The `find_tables()` operation caused the Python process to terminate.
- The process returned exit code `0xC0000005` (Access Violation).
- The installed PyMuPDF version was 2.2.

### Proposed Solution

Test a pinned PyMuPDF version (1.26.5) to investigate whether the crash is version-dependent.

### Lesson Learned

Unpinned dependencies may introduce compatibility issues. Automated unit tests alone are insufficient to guarantee successful execution against the actual document corpus.

### Status

Pending verification after dependency changes.

## Native Crash During PDF Table Extraction

### Problem

The pipeline terminated unexpectedly while processing `doc_04.pdf` on Windows.

### Investigation

- All eight automated tests passed.
- Native PDF text extraction worked successfully.
- The `find_tables()` operation caused the Python process to terminate.
- The process returned exit code `0xC0000005` (Access Violation).
- The installed PyMuPDF version was 2.2.

### Solution

Downgraded PyMuPDF to version 1.26.5 and pinned the dependency in `requirements.txt`.

### Verification

- All eight automated tests passed.
- The complete pipeline executed successfully with and without OCR.
- Text was extracted from 19 documents without OCR and all 20 documents with OCR.
- The pipeline extracted 597 candidate mentions without OCR and 607 with OCR.
- A total of 42 candidate relationships were extracted.
- Five non-blocking SWIG-related deprecation warnings were observed.

### Lesson Learned

Dependency version pinning improves reproducibility. Passing unit tests does not guarantee successful execution against the actual document corpus. Integration testing on real documents is necessary to identify native-library compatibility issues.

### Status

Resolved in the current Windows environment. Extraction accuracy still requires manual verification.