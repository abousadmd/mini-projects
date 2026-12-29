# Task board

A small React and Bootstrap board for organizing tasks by status. It has a task form, search, filters, status changes and removal. The frontend now uses the Python JSON API and stores tasks in MongoDB, so changes survive a reload.

Requires Node.js 24, Python 3.12 and a local MongoDB Community Server. Start MongoDB locally, then open two terminals from this directory.

Terminal 1:

```sh
python -m pip install -r requirements-api.txt
python api.py
```

Terminal 2:

```sh
npm ci
npm run dev
```

Open http://127.0.0.1:5173. The Vite proxy forwards API requests to the local Python server on port 8766. If the API cannot be reached, the board shows an error and a Refresh button instead of pretending changes were saved. Set `TASKBOARD_API_PORT` to the same port in both terminal environments if changing the default.

```sh
npm test
npm run build
npm run preview
```

The development and preview servers are local only. See [API setup and tests](API.md) for MongoDB configuration and integration testing. This is a local demo without application authentication; do not expose it to the internet. Do not commit node_modules or dist.

For an optional DOM integration test using the built React app and a real
local API, run the API against a disposable MongoDB database (for example
`TASKBOARD_DB=taskboard_browser_test`), run `npm run build`,
then `npm run preview`. Set `TASKBOARD_TEST_UI_URL=http://127.0.0.1:4173`
and run `npm run test:integration`. The test creates and removes a
synthetic task, checks reload persistence and error recovery using jsdom.
It is not a full graphical browser test.
