import json
import threading
import unittest
from http.server import ThreadingHTTPServer
from urllib.request import urlopen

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
        self.assertIsNone(server.find_medicine("unknown medicine"))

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

        with urlopen(self.base_url + "/api/search?q=unknown") as response:
            self.assertFalse(json.loads(response.read())["valid"])


if __name__ == "__main__":
    unittest.main()
