import json
import threading
import unittest
from http.server import ThreadingHTTPServer
from urllib.error import HTTPError
from urllib.request import urlopen
from unittest.mock import patch

import server


class ServerTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.httpd = ThreadingHTTPServer(("127.0.0.1", 0), server.Handler)
        cls.thread = threading.Thread(target=cls.httpd.serve_forever)
        cls.thread.start()
        cls.base_url = "http://127.0.0.1:{0}".format(cls.httpd.server_port)

    @classmethod
    def tearDownClass(cls):
        cls.httpd.shutdown()
        cls.thread.join()
        cls.httpd.server_close()

    def test_lookup_supports_aliases_and_normalizes_input(self):
        self.assertEqual(server.find_medicine(" Panadol ")["name"], "Paracetamol")
        self.assertEqual(server.find_medicine("Ibuprofen 400mg")["name"], "Ibuprofen")
        self.assertEqual(server.find_medicine("ibu")["name"], "Ibuprofen")
        self.assertEqual(server.find_medicine("cet")["name"], "Cetirizine")
        self.assertEqual(server.find_medicine("acetaminophen")["name"], "Paracetamol")
        self.assertIsNone(server.find_medicine("unknown medicine"))

    def test_all_curated_medicine_names_resolve(self):
        with open("medicines.json", encoding="utf-8") as data_file:
            data = json.load(data_file)
        for name in data["curatedNames"]:
            with self.subTest(name=name):
                result = server.find_medicine(name)
                self.assertIsNotNone(result, name)
                self.assertTrue(result["valid"], name)

    def test_root_serves_static_site_and_shared_data(self):
        with urlopen(self.base_url + "/") as response:
            self.assertEqual(response.status, 200)
            self.assertIn(b"MediGuide", response.read())

        with urlopen(self.base_url + "/medicines.json") as response:
            data = json.loads(response.read())
        self.assertIn("paracetamol", data["medicines"])
        self.assertEqual(data["aliases"]["panadol"], "paracetamol")

    def test_search_endpoint_returns_medicine_and_not_found(self):
        with urlopen(self.base_url + "/api/search?q=Panadol") as response:
            self.assertEqual(json.loads(response.read())["name"], "Paracetamol")

        with urlopen(self.base_url + "/api/search?q=ibu") as response:
            self.assertEqual(json.loads(response.read())["name"], "Ibuprofen")

        with patch("server.search_openfda", return_value=None):
            with urlopen(self.base_url + "/api/search?q=unknown") as response:
                self.assertFalse(json.loads(response.read())["valid"])

    def test_search_endpoint_returns_backend_openfda_result(self):
        openfda_result = {"valid": True, "name": "Example Medicine"}
        with patch("server.search_openfda", return_value=openfda_result) as search_openfda:
            with urlopen(self.base_url + "/api/search?q=unlisted") as response:
                self.assertEqual(json.loads(response.read()), openfda_result)
        search_openfda.assert_called_once_with("unlisted")

    def test_search_endpoint_reports_live_service_failure(self):
        with patch("server.search_openfda", side_effect=OSError("service unavailable")):
            with self.assertRaises(HTTPError) as error:
                urlopen(self.base_url + "/api/search?q=unlisted")

        self.assertEqual(error.exception.code, 502)
        payload = json.loads(error.exception.read())
        error.exception.close()
        self.assertFalse(payload["valid"])
        self.assertIn("temporarily unavailable", payload["message"])


if __name__ == "__main__":
    unittest.main()
