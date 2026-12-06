# MediGuide

MediGuide is a responsive, browser-based medicine information guide that works on desktop and mobile browsers. Use the English/Urdu toggle to change the interface and medicine guidance; Urdu uses a right-to-left layout. Search uses the bundled `medicines.json` file, so names and searches are not sent to an API. Photo lookup only checks whether a supported medicine name appears in the image filename; it does not perform OCR or upload the image.

## Run locally

Requires Python 3. Run:

```powershell
python server.py
```

Open <http://localhost:8000>. The server also reads the `PORT` environment variable when provided by a hosting platform.

## GitHub Pages

The site can be hosted as a static GitHub Pages site from the repository root. `index.html` and `medicines.json` must stay together. GitHub Pages does not run `server.py`; the browser uses the same bundled data without a Python backend.

The medicine list is educational and limited to the entries in `medicines.json`. It is not a diagnosis or prescription; consult a qualified healthcare professional.
