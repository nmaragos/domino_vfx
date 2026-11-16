# M10 · Reuse CSV mappings

## 2026-11-16

Added **Reuse mapping** to the column dialog. An earlier import is compatible when all three saved headings are still present. The latest compatible import with the same filename appears as a suggestion. Operators can review and edit the mapping before importing.

Chrome verified that a revised export with reordered headings offered only compatible mappings. Editing a column cleared the reuse selection. Importing the revised file saved a new ID and fingerprint, retained the selected mapping, and generated and passed a validation for the revised range. The HTTP suite checked that separately imported cut and delivery mappings remain available.
