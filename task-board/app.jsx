import React, { useEffect, useRef, useState } from 'react';
import { createRoot } from 'react-dom/client';
import 'bootstrap/dist/css/bootstrap.min.css';
import { filterTasks, statuses } from './model.js';

const labels = { todo: 'To do', doing: 'In progress', done: 'Done' };
async function request(path, method = 'GET', body, signal) {
  const response = await fetch('/api/tasks' + path, {
    method, signal,
    ...(body === undefined ? {} : {
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify(body)
    })
  });
  if (response.status === 204) return null;
  const result = await response.json().catch(() => null);
  if (!response.ok) {
    throw new Error(result?.error || 'The task API is unavailable.');
  }
  if (result === null) throw new Error('The task API returned an invalid response.');
  return result;
}

function App() {
  const [tasks, setTasks] = useState([]);
  const [title, setTitle] = useState('');
  const [query, setQuery] = useState('');
  const [filter, setFilter] = useState('all');
  const [error, setError] = useState('');
  const [loading, setLoading] = useState(true);
  const [connected, setConnected] = useState(false);
  const [saving, setSaving] = useState(false);
  const busy = useRef(false);
  const visible = filterTasks(tasks, query, filter);
  const columns = filter === 'all' ? statuses : [filter];

  async function load(signal) {
    if (busy.current) return;
    busy.current = true;
    setLoading(true);
    setError('');
    try {
      const rows = await request('', 'GET', undefined, signal);
      if (!Array.isArray(rows)) throw new Error('The task API returned an invalid list.');
      setTasks(rows);
      setConnected(true);
    } catch (err) {
      if (err.name === 'AbortError') return;
      setConnected(false);
      setError('Could not load tasks. Start the local API and MongoDB, then retry.');
    } finally {
      busy.current = false;
      if (!signal?.aborted) setLoading(false);
    }
  }

  useEffect(() => {
    const controller = new AbortController();
    load(controller.signal);
    return () => controller.abort();
  }, []);

  async function change(action) {
    if (!connected || busy.current) return;
    busy.current = true;
    setSaving(true);
    setError('');
    try {
      await action();
    } catch (err) {
      setError(err.message + ' Refresh the list before retrying if the request was interrupted.');
      setConnected(false);
    } finally {
      busy.current = false;
      setSaving(false);
    }
  }

  function submit(event) {
    event.preventDefault();
    const clean = title.trim();
    if (!clean || clean.length > 100) {
      setError('Use a title of 1–100 characters.');
      return;
    }
    change(async () => {
      const created = await request('', 'POST', { title: clean });
      setTasks(current => [...current, created]);
      setTitle('');
    });
  }

  function move(id, status) {
    change(async () => {
      const updated = await request('/' + encodeURIComponent(id), 'PATCH', { status });
      setTasks(current => current.map(t => t.id === id ? updated : t));
    });
  }

  function remove(id) {
    change(async () => {
      await request('/' + encodeURIComponent(id), 'DELETE');
      setTasks(current => current.filter(t => t.id !== id));
    });
  }

  const blocked = loading || saving || !connected;
  return (
    <main className="container py-5" style={{ maxWidth: 1100 }}>
      <div className="d-flex flex-wrap align-items-center justify-content-between gap-3 mb-4">
        <div><p className="text-secondary mb-1">Workspace / Tasks</p><h1 className="fw-bold mb-1">Task board</h1><p className="text-secondary mb-0">Plan work and track what is finished.</p></div>
        <span className="badge rounded-pill text-bg-dark p-3">{tasks.filter(t => t.status === 'done').length} / {tasks.length} completed</span>
      </div>
      <div className="alert alert-light border d-flex align-items-center justify-content-between gap-2 small">
        <span role="status">{loading ? 'Loading tasks…' : saving ? 'Saving…' : connected ? 'Connected to the local task API.' : 'The local task API is unavailable.'}</span>
        <button className="btn btn-sm btn-outline-secondary" type="button" disabled={loading || saving} onClick={() => load()}>Refresh</button>
      </div>
      {error && <div className="alert alert-warning" role="alert">{error}</div>}
      <form className="card card-body mb-3" onSubmit={submit}>
        <label className="form-label fw-semibold" htmlFor="title">New task</label>
        <div className="input-group">
          <input id="title" className="form-control" maxLength={100} value={title} disabled={blocked} onChange={e => setTitle(e.target.value)} placeholder="What needs doing?"/>
          <button className="btn btn-primary" type="submit" disabled={blocked}>Add task</button>
        </div>
      </form>
      <div className="row g-2 mb-4">
        <div className="col-sm-8"><label htmlFor="search" className="form-label">Search tasks</label><input id="search" type="search" className="form-control" value={query} onChange={e => setQuery(e.target.value)} placeholder="Search title"/></div>
        <div className="col-sm-4"><label htmlFor="filter" className="form-label">Status</label><select id="filter" className="form-select" value={filter} onChange={e => setFilter(e.target.value)}><option value="all">All statuses</option>{statuses.map(s => <option key={s} value={s}>{labels[s]}</option>)}</select></div>
      </div>
      <div className="row g-3">
        {columns.map(status => {
          const items = visible.filter(t => t.status === status);
          return <section key={status} className={columns.length === 1 ? 'col-12' : 'col-lg-4'} aria-label={labels[status]}>
            <div className="bg-body-tertiary border rounded-3 p-3 h-100">
              <div className="d-flex justify-content-between align-items-center mb-3"><h2 className="h5 mb-0">{labels[status]}</h2><span className="badge text-bg-secondary">{items.length}</span></div>
              {items.length === 0 && <p className="text-secondary small">{loading ? 'Loading…' : !connected ? 'Refresh after connecting to the API.' : 'No matching tasks.'}</p>}
              {items.map(t => <article className="card mb-2" key={t.id}><div className="card-body"><p className="fw-semibold text-break">{t.title}</p>
                <label htmlFor={'status-' + t.id} className="visually-hidden">Status for {t.title}</label>
                <select id={'status-' + t.id} className="form-select form-select-sm mb-2" value={t.status} disabled={blocked} onChange={e => move(t.id, e.target.value)}>{statuses.map(s => <option key={s} value={s}>{labels[s]}</option>)}</select>
                <button className="btn btn-outline-danger btn-sm" type="button" disabled={blocked} onClick={() => remove(t.id)}>Remove<span className="visually-hidden"> {t.title}</span></button>
              </div></article>)}
            </div></section>;
        })}
      </div>
    </main>
  );
}

createRoot(document.getElementById('root')).render(<App />);
