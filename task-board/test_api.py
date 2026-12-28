"""Real MongoDB route tests. Requires an isolated server on localhost."""
import json
import os
import subprocess
import sys
import time
import unittest
from pathlib import Path
from urllib.error import HTTPError, URLError
from urllib.request import Request, urlopen
from uuid import uuid4

RUN = os.environ.get("TASKBOARD_TEST_MONGO_PORT")


@unittest.skipUnless(RUN, "Set TASKBOARD_TEST_MONGO_PORT to a disposable local MongoDB server.")
class ApiIntegration(unittest.TestCase):
    def setUp(self):
        self.database = "taskboard_test_" + uuid4().hex
        self.port = int(os.environ.get("TASKBOARD_TEST_API_PORT", "18766"))
        self.url = f"http://127.0.0.1:{self.port}"
        self.proc = None
        self.addCleanup(self.stop)
        self.start()

    def start(self):
        env = dict(os.environ, TASKBOARD_DB=self.database, TASKBOARD_MONGO_PORT=RUN,
                   TASKBOARD_API_PORT=str(self.port))
        self.proc = subprocess.Popen([sys.executable, str(Path(__file__).with_name("api.py"))],
                                     env=env, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        for _ in range(50):
            if self.proc.poll() is not None:
                self.fail("API failed to start")
            try:
                if self.request("GET", "/api/health") == (200, {"ok": True}):
                    return
            except URLError:
                time.sleep(0.1)
        self.fail("API not ready")

    def stop(self):
        if self.proc and self.proc.poll() is None:
            self.proc.terminate()
            self.proc.wait(timeout=5)
        self.proc = None

    def request(self, method, route, payload=None):
        body = None if payload is None else json.dumps(payload).encode()
        req = Request(self.url + route, data=body, method=method,
                      headers={"Content-Type": "application/json"})
        try:
            with urlopen(req, timeout=5) as response:
                raw = response.read()
                return response.status, json.loads(raw) if raw else None
        except HTTPError as response:
            return response.code, json.loads(response.read())

    def test_lifecycle_and_restart(self):
        self.assertEqual(self.request("GET", "/api/tasks"), (200, []))
        code, task = self.request("POST", "/api/tasks", {"title": "  Review notes  "})
        self.assertEqual(code, 201)
        self.assertEqual(task["title"], "Review notes")
        self.assertEqual(task["status"], "todo")
        route = "/api/tasks/" + task["id"]
        self.assertEqual(self.request("PATCH", route, {"status": "doing"})[0], 200)
        self.stop()
        self.start()
        self.assertEqual(self.request("GET", "/api/tasks"),
                         (200, [dict(task, status="doing")]))
        self.assertEqual(self.request("PATCH", route, {"status": "done"})[0], 200)
        self.assertEqual(self.request("DELETE", route), (204, None))
        self.assertEqual(self.request("GET", "/api/tasks"), (200, []))
        self.assertEqual(self.request("DELETE", route)[0], 404)

    def test_invalid_requests_leave_storage_unchanged(self):
        for body in ({"title": ""}, {"title": " "}, {"title": "x" * 101},
                     {"title": 17}, {"title": "test", "status": "done"}, []):
            with self.subTest(body=body):
                self.assertEqual(self.request("POST", "/api/tasks", body)[0], 400)
        code, task = self.request("POST", "/api/tasks", {"title": "valid"})
        self.assertEqual(code, 201)
        route = "/api/tasks/" + task["id"]
        self.assertEqual(self.request("PATCH", route, {"status": "bad"})[0], 400)
        self.assertEqual(self.request("PATCH", "/api/tasks/" + "0" * 32,
                                      {"status": "done"})[0], 404)
        self.assertEqual(self.request("GET", "/api/tasks"), (200, [task]))


if __name__ == "__main__":
    unittest.main()
