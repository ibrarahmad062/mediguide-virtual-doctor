import json
import os
import re
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import parse_qs, urlparse

ROOT = Path(__file__).resolve().parent
with (ROOT / "medicines.json").open(encoding="utf-8") as data_file:
    MEDICINE_DATA = json.load(data_file)
MEDICINES = MEDICINE_DATA["medicines"]
ALIASES = MEDICINE_DATA["aliases"]


def find_medicine(term):
    key = re.sub(r"[^a-z]", "", term.lower())
    key = ALIASES.get(key, key)
    return MEDICINES.get(key)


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
            data = find_medicine(query)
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
