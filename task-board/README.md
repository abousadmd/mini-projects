# Task board

A small React and Bootstrap board for organizing tasks by status. It has a task form, search, filters, status changes and removal. The current frontend is an in-memory demo; refreshing resets it. A Python API and MongoDB persistence will be added separately.

Requires Node.js 24 (the development version used for this build).

```sh
npm ci
npm run dev
npm test
npm run build
```

The dev server binds to localhost. The tests cover the task model, validation, moves, filters and removal. Do not commit node_modules or dist.
