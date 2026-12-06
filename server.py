import html
import json
import os
import re
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.error import HTTPError
from urllib.parse import parse_qs, urlencode, urlparse
from urllib.request import Request, urlopen

ROOT = Path(__file__).resolve().parent
with (ROOT / "medicines.json").open(encoding="utf-8") as data_file:
    MEDICINE_DATA = json.load(data_file)
MEDICINES = MEDICINE_DATA["medicines"]
ALIASES = MEDICINE_DATA["aliases"]
CURATED_NAMES = MEDICINE_DATA.get("curatedNames", [])
OPENFDA_CACHE = {}
OPENFDA_USER_AGENT = "MediGuide-Educational-Search/1.0"


def normalize_medicine_name(value):
    return re.sub(r"[^a-z]", "", str(value).lower())


def make_curated_result(name):
    return {
        "valid": True,
        "name": name,
        "generic": name,
        "category": "Curated medicine name",
        "rx": "Check local prescription status",
        "formula": "",
        "formulaNote": "Educational name-only entry",
        "uses": [],
        "advantages": [],
        "disadvantages": [],
        "sideEffects": [],
        "warnings": ["Availability, strength and approved use vary by country. Consult a pharmacist or qualified healthcare professional."]
    }


def find_medicine(term):
    key = re.sub(r"\d+\s*(?:mg|mcg|g|ml|tablets?|capsules?|syrups?|solutions?)?", "", str(term).lower())
    key = normalize_medicine_name(key)
    if not key:
        return None

    key = ALIASES.get(key, key)
    if key in MEDICINES:
        return MEDICINES[key]

    if len(key) < 3:
        return None

    for medicine_key, medicine in MEDICINES.items():
        searchable = [
            medicine_key,
            medicine.get("name", ""),
            medicine.get("generic", ""),
        ]
        if any(re.sub(r"[^a-z]", "", str(value).lower()).startswith(key) for value in searchable):
            return medicine

    for alias, medicine_key in ALIASES.items():
        if alias.startswith(key):
            return MEDICINES.get(medicine_key)

    for medicine_name in CURATED_NAMES:
        normalized_name = normalize_medicine_name(medicine_name)
        if normalized_name == key:
            return make_curated_result(medicine_name)

    if len(key) >= 3:
        for medicine_name in CURATED_NAMES:
            normalized_name = normalize_medicine_name(medicine_name)
            if normalized_name.startswith(key):
                return make_curated_result(medicine_name)

    return None


def normalize_openfda_name(value):
    if value is None:
        return ""
    if isinstance(value, list):
        return next((str(item).strip() for item in value if str(item).strip()), "")
    return str(value).strip()


def extract_label_items(label, fields):
    for field in fields:
        value = label.get(field)
        if isinstance(value, list):
            text = " ".join(str(item).strip() for item in value if str(item).strip())
        else:
            text = str(value).strip() if value is not None else ""
        if not text:
            continue
        text = html.unescape(re.sub(r"<[^>]*>", " ", text))
        text = re.sub(r"\s+", " ", text).strip()
        sentences = [item.strip() for item in re.split(r"(?<=[.!?])\s+", text) if item.strip()]
        if sentences:
            return [
                item if len(item) <= 360 else item[:357].rstrip() + "..."
                for item in sentences[:3]
            ]
    return []


def search_openfda(term):
    key = re.sub(r"\d+\s*(?:mg|mcg|g|ml|tablets?|capsules?|syrups?|solutions?)?", "", str(term).lower())
    key = re.sub(r"[^a-z0-9\s]", " ", key).strip()
    if len(key) < 2:
        return None
    if key in OPENFDA_CACHE:
        return OPENFDA_CACHE[key]

    search = "openfda.brand_name:{0} openfda.generic_name:{0}".format(key.replace(" ", "+"))
    url = "https://api.fda.gov/drug/label.json?" + urlencode({"search": search, "limit": 10})
    request = Request(url, headers={"User-Agent": OPENFDA_USER_AGENT})
    try:
        with urlopen(request, timeout=8) as response:
            payload = json.loads(response.read().decode("utf-8"))
    except HTTPError as error:
        if error.code == 404:
            OPENFDA_CACHE[key] = None
            return None
        raise

    for result in payload.get("results", []):
        openfda = result.get("openfda", {})
        brand_name = normalize_openfda_name(openfda.get("brand_name"))
        generic_name = normalize_openfda_name(openfda.get("generic_name"))
        dosage_forms = openfda.get("dosage_form", [])
        name = brand_name or generic_name
        if not name:
            continue
        data = {
            "valid": True,
            "name": name,
            "generic": generic_name or "Not listed by openFDA",
            "category": "Dosage form: " + (", ".join(dosage_forms[:3]) if dosage_forms else "Not listed"),
            "rx": "Check local prescription status",
            "formula": "",
            "formulaNote": "Drug-label information source: openFDA; formula lookup uses PubChem",
            "uses": extract_label_items(result, ("indications_and_usage", "purpose")),
            "advantages": [],
            "disadvantages": extract_label_items(result, ("contraindications",)),
            "sideEffects": extract_label_items(result, ("adverse_reactions",)),
            "warnings": extract_label_items(result, ("boxed_warning", "warnings_and_cautions", "warnings", "do_not_use"))
                or ["Medication availability and labeling vary by country. Consult a pharmacist or qualified healthcare professional."]
        }
        OPENFDA_CACHE[key] = data
        return data
    OPENFDA_CACHE[key] = None
    return None


class Handler(BaseHTTPRequestHandler):
    def send_json(self, status, data):
        body = json.dumps(data).encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        self.wfile.write(body)

    def do_GET(self):
        parsed = urlparse(self.path)
        if parsed.path == "/api/search":
            query = parse_qs(parsed.query).get("q", [""])[0]
            try:
                data = find_medicine(query)
                if not data or data.get("formulaNote") == "Educational name-only entry":
                    live_data = search_openfda(query)
                    if live_data:
                        data = live_data
            except (HTTPError, OSError, TimeoutError, json.JSONDecodeError, UnicodeError) as error:
                self.log_error("Live medicine search failed: %s", error)
                self.send_json(502, {"valid": False, "message": "Live medicine search is temporarily unavailable. Please try again."})
                return
            if data:
                self.send_json(200, data)
            else:
                self.send_json(200, {"valid": False, "message": "No matching medicine was found in the built-in database. Try Paracetamol, Ibuprofen, Cetirizine, Omeprazole or Amoxicillin."})
            return
        static_files = {
            "/": "index.html",
            "/index.html": "index.html",
            "/Virtual Doctor.html": "index.html",
            "/medicines.json": "medicines.json"
        }
        if parsed.path in static_files:
            file_path = ROOT / static_files[parsed.path]
            if file_path.exists():
                body = file_path.read_bytes()
                self.send_response(200)
                content_type = "application/json" if file_path.suffix == ".json" else "text/html"
                self.send_header("Content-Type", content_type + "; charset=utf-8")
                self.send_header("Content-Length", str(len(body)))
                self.end_headers()
                self.wfile.write(body)
                return
        self.send_json(404, {"valid": False, "message": "Page not found"})

    def do_POST(self):
        parsed = urlparse(self.path)
        if parsed.path != "/api/photo":
            self.send_json(404, {"valid": False, "message": "Endpoint not found"})
            return
        content_type = self.headers.get("Content-Type", "")
        if "multipart/form-data" not in content_type:
            self.send_json(400, {"valid": False, "message": "A photo file is required."})
            return
        length = int(self.headers.get("Content-Length", "0"))
        body = self.rfile.read(length)
        text = body.decode("latin1", errors="ignore").lower()
        found = None
        for term in list(MEDICINES) + list(ALIASES):
            if term in text:
                found = find_medicine(term)
                break
        if found:
            self.send_json(200, found)
        else:
            self.send_json(200, {"valid": False, "message": "The photo could not be matched automatically. Try a clear photo named after the medicine or enter the medicine name."})

    def log_message(self, format, *args):
        return


if __name__ == "__main__":
    port = int(os.environ.get("PORT", "8000"))
    server = ThreadingHTTPServer(("0.0.0.0", port), Handler)
    print("MediGuide is running at http://localhost:{0}".format(port))
    server.serve_forever()
