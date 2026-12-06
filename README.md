# MediGuide

MediGuide is a responsive medicine information guide that works on desktop and mobile browsers. Use the English/Urdu toggle to change the interface and medicine guidance; Urdu uses a right-to-left layout. Search checks the bundled `medicines.json` guide first. Name-only entries are enriched with official US drug-label fields from openFDA (labeled uses, contraindications, warnings and adverse reactions); molecular formulas are looked up through PubChem. These sources may not cover every medicine, country or detail, so unavailable fields are identified rather than guessed. The app does not claim universal advantages: benefits depend on the condition and individual, and the labeled uses are shown instead. Photo lookup uses Tesseract.js to read printed medicine-package text in the browser; the first scan downloads the OCR engine and English model, but the image itself is not uploaded. OCR may be inaccurate, so confirm the medicine and strength with a pharmacist.

## Run locally

Requires Python 3. Run:

```powershell
python server.py
```

Open <http://localhost:8000>. The server also reads the `PORT` environment variable when provided by a hosting platform.

## Deploy the backend to AWS

The backend and website are served together by one AWS Elastic Beanstalk Python environment. The search page uses `/api/search` on that same server; static GitHub Pages hosting continues to use its browser-based fallback.

1. Install and configure the AWS CLI and Elastic Beanstalk CLI, and make sure your AWS account has permission to create Elastic Beanstalk resources.
2. From this project folder, initialize and deploy (replace the region with one available to you):

```powershell
python -m pip install awsebcli
aws configure
eb init -p python-3.12 mediguide --region us-east-1
eb create mediguide-prod
eb open
```

For later updates, run `eb deploy`. Elastic Beanstalk provisions AWS resources that may incur charges; review the estimate in your AWS account before creating the environment. The server needs outbound HTTPS access to `api.fda.gov` for searches not found in the bundled medicine list.

## GitHub Pages

The site can be hosted as a static GitHub Pages site from the repository root. `index.html` and `medicines.json` must stay together. GitHub Pages does not run `server.py`; the browser uses the same bundled data without a Python backend.

The medicine list is educational and limited to the entries in `medicines.json`. It is not a diagnosis or prescription; consult a qualified healthcare professional.
