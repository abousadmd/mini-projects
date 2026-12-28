# Task board API

The Python API stores tasks in MongoDB on localhost. It is independent of the current in-memory React demo; the frontend will connect to these routes separately.

Use Python 3.12 and a running local MongoDB Community Server. Install the driver from this directory:

```sh
python -m pip install -r requirements-api.txt
python api.py
```

The server binds to `127.0.0.1:8766`, uses MongoDB on `127.0.0.1:27017`, and creates a `taskboard.tasks` collection when the first task is added. Set `TASKBOARD_MONGO_PORT`, `TASKBOARD_API_PORT`, or `TASKBOARD_DB` (a dedicated `taskboard_<suffix>` database) if needed. This is a local demo; it has no application authentication and must not be exposed to the internet.

| Method | Path | JSON body |
| --- | --- | --- |
| GET | /api/health | none |
| GET | /api/tasks | none |
| POST | /api/tasks | {"title":"Review notes"} |
| PATCH | /api/tasks/{id} | {"status":"doing"} |
| DELETE | /api/tasks/{id} | none |

A new task gets an ID and the status `todo`. Other statuses are `doing` and `done`. Titles are trimmed and limited to 100 characters; malformed requests are rejected.

To run the integration tests, set `TASKBOARD_TEST_MONGO_PORT` to a disposable localhost MongoDB server's port, then run `python -m unittest -v test_api`. Each test creates a uniquely named synthetic database with prefix `taskboard_test_`, which you can remove from that disposable server afterward. Tests verify HTTP creation, movement, deletion, validation, and persistence across an API process restart. The running React prototype is unchanged.

Verified with Python 3.12.16, MongoDB Community Server 7.0.24 and PyMongo 4.15.5. Both live integration tests passed.
