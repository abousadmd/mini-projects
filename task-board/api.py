"""Local JSON API for the task board. Run with Python and a local MongoDB server."""
import json
import os
import re
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import urlsplit
from uuid import uuid4

from pymongo import MongoClient
from pymongo.errors import PyMongoError

STATUSES = ("todo", "doing", "done")
TASK_PATH = re.compile(r"/api/tasks/([0-9a-f]{32})")
DATABASE_NAME = re.compile(r"taskboard(?:_[a-z0-9_]{1,40})?")
MAX_BODY = 4096


class ApiError(Exception):
    def __init__(self, status, message):
        self.status, self.message = status, message


def public_task(row):
    return {"id": row["_id"], "title": row["title"], "status": row["status"]}


class TaskStore:
    def __init__(self, collection):
        self.collection = collection

    def all(self):
        return [public_task(row) for row in self.collection.find().sort([("created_order", 1), ("_id", 1)])]

    def add(self, title):
        if not isinstance(title, str) or not 1 <= len(title.strip()) <= 100:
            raise ApiError(400, "Use a title of 1–100 characters.")
        from datetime import datetime, timezone
        row = {"_id": uuid4().hex, "title": title.strip(), "status": "todo",
               "created_order": datetime.now(timezone.utc)}
        self.collection.insert_one(row)
        return public_task(row)

    def move(self, task_id, status):
        if status not in STATUSES:
            raise ApiError(400, "Invalid status.")
        from pymongo import ReturnDocument
        row = self.collection.find_one_and_update(
            {"_id": task_id}, {"$set": {"status": status}}, return_document=ReturnDocument.AFTER)
        if row is None:
            raise ApiError(404, "Task not found.")
        return public_task(row)

    def remove(self, task_id):
        if self.collection.delete_one({"_id": task_id}).deleted_count != 1:
            raise ApiError(404, "Task not found.")


def make_handler(store):
    class Handler(BaseHTTPRequestHandler):
        def reply(self, status, payload=None):
            self.send_response(status)
            self.send_header("Cache-Control", "no-store")
            if payload is not None:
                body = json.dumps(payload, ensure_ascii=False).encode("utf-8")
                self.send_header("Content-Type", "application/json; charset=utf-8")
                self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            if payload is not None:
                self.wfile.write(body)

        def body(self, expected):
            if self.headers.get_content_type() != "application/json":
                raise ApiError(415, "Send application/json.")
            try:
                length = int(self.headers.get("Content-Length", "-1"))
            except ValueError:
                raise ApiError(400, "Invalid body length.")
            if length < 1 or length > MAX_BODY:
                raise ApiError(400, "Request body must be 1–4096 bytes.")
            try:
                obj = json.loads(self.rfile.read(length).decode("utf-8"))
            except (UnicodeError, ValueError):
                raise ApiError(400, "Invalid JSON.")
            if not isinstance(obj, dict) or set(obj) != set(expected):
                raise ApiError(400, "Unexpected or missing fields.")
            return obj

        def handle_method(self, method):
            # Local-only prototype; no cross-origin access or external service binding.
            path = urlsplit(self.path).path
            match = TASK_PATH.fullmatch(path)
            try:
                host = self.headers.get("Host", "")
                allowed = (f"127.0.0.1:{self.server.server_port}", f"localhost:{self.server.server_port}",
                           "127.0.0.1", "localhost")
                if host not in allowed:
                    raise ApiError(403, "Local requests only.")
                origin = self.headers.get("Origin")
                if origin and origin not in ("http://" + host,):
                    raise ApiError(403, "Cross-origin requests are not supported.")
                if path == "/api/health" and method == "GET":
                    store.collection.database.command("ping")
                    self.reply(200, {"ok": True})
                elif path == "/api/tasks" and method == "GET":
                    self.reply(200, store.all())
                elif path == "/api/tasks" and method == "POST":
                    self.reply(201, store.add(self.body({"title"})["title"]))
                elif match and method == "PATCH":
                    self.reply(200, store.move(match.group(1), self.body({"status"})["status"]))
                elif match and method == "DELETE":
                    store.remove(match.group(1))
                    self.reply(204)
                elif path in ("/api/health", "/api/tasks") or match:
                    self.reply(405, {"error": "Method not allowed."})
                else:
                    self.reply(404, {"error": "Route not found."})
            except ApiError as exc:
                self.reply(exc.status, {"error": exc.message})
            except PyMongoError:
                self.reply(503, {"error": "Local database unavailable."})

        def do_GET(self):
            self.handle_method("GET")

        def do_POST(self):
            self.handle_method("POST")

        def do_PATCH(self):
            self.handle_method("PATCH")

        def do_DELETE(self):
            self.handle_method("DELETE")

    return Handler


def main():
    database = os.environ.get("TASKBOARD_DB", "taskboard")
    if not DATABASE_NAME.fullmatch(database):
        raise SystemExit("TASKBOARD_DB must be taskboard or taskboard_<suffix>.")
    mongo_port = int(os.environ.get("TASKBOARD_MONGO_PORT", "27017"))
    api_port = int(os.environ.get("TASKBOARD_API_PORT", "8766"))
    with MongoClient("127.0.0.1", mongo_port, serverSelectionTimeoutMS=2000,
                     connectTimeoutMS=2000, socketTimeoutMS=3000) as client:
        client.admin.command("ping")
        store = TaskStore(client[database]["tasks"])
        with ThreadingHTTPServer(("127.0.0.1", api_port), make_handler(store)) as server:
            print(f"Task API listening on http://127.0.0.1:{api_port}", flush=True)
            server.serve_forever()


if __name__ == "__main__":
    main()
