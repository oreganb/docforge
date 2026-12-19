# Self-hosted third-party browser libraries (F-11)

Served from this site so the Redact page makes no request to a CDN.
Fetched with `npm pack` (registry integrity checked by npm) on 2026-12-19.

| Path | Package | Version | Licence |
|---|---|---|---|
| pdfjs-3.11.174/ | pdfjs-dist | 3.11.174 | Apache-2.0 (LICENSE) |
| tesseract-5.1.1/ | tesseract.js | 5.1.1 | Apache-2.0 (LICENSE.md) |
| tesseract-core-5.1.1/ | tesseract.js-core (LSTM builds only) | 5.1.1 | Apache-2.0 (LICENSE) |
| tessdata/4.0.0_best_int/eng.traineddata.gz | @tesseract.js-data/eng (from tesseract-ocr/tessdata) | 1.0.0 / 4.0.0_best_int | package MIT; tessdata Apache-2.0 |

Update all paths in `home/docforge_redact.php` and `js/redact-ocr.js` together.
