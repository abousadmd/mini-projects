import React, { useState } from 'react';
import { createRoot } from 'react-dom/client';
import 'bootstrap/dist/css/bootstrap.min.css';
import { addTask, moveTask, removeTask, filterTasks, statuses } from './model.js';

const labels = { todo: 'To do', doing: 'In progress', done: 'Done' };
const initial = [
  { id: 'example-1', title: 'Plan the week', status: 'todo' },
  { id: 'example-2', title: 'Review project notes', status: 'doing' },
  { id: 'example-3', title: 'Set up the workspace', status: 'done' }
];

function App() {
  const [tasks, setTasks] = useState(initial);
  const [title, setTitle] = useState('');
  const [query, setQuery] = useState('');
  const [filter, setFilter] = useState('all');
  const [error, setError] = useState('');
  const visible = filterTasks(tasks, query, filter);
  const columns = filter === 'all' ? statuses : [filter];
  function submit(event) {
    event.preventDefault();
    try {
      setTasks(addTask(tasks, title, crypto.randomUUID()));
      setTitle('');
      setError('');
    } catch (err) {
      setError(err.message);
    }
  }
  return (
    <main className="container py-5" style={{ maxWidth: 1100 }}>
      <div className="d-flex flex-wrap align-items-center justify-content-between gap-3 mb-4">
        <div><p className="text-secondary mb-1">Workspace / Tasks</p><h1 className="fw-bold mb-1">Task board</h1><p className="text-secondary mb-0">Plan work and track what is finished.</p></div>
        <span className="badge rounded-pill text-bg-dark p-3">{tasks.filter(t => t.status === 'done').length} / {tasks.length} completed</span>
      </div>
      <div className="alert alert-light border small">Demo mode. Changes are kept in this page only; database persistence is not connected yet.</div>
      <form className="card card-body mb-3" onSubmit={submit}>
        <label className="form-label fw-semibold" htmlFor="title">New task</label>
        <div className="input-group">
          <input id="title" className="form-control" maxLength={100} value={title} onChange={e => setTitle(e.target.value)} placeholder="What needs doing?"/>
          <button className="btn btn-primary" type="submit">Add task</button>
        </div>
        {error && <p className="text-danger mt-2 mb-0" role="alert">{error}</p>}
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
              {items.length === 0 && <p className="text-secondary small">No matching tasks.</p>}
              {items.map(t => <article className="card mb-2" key={t.id}><div className="card-body"><p className="fw-semibold text-break">{t.title}</p>
                <label htmlFor={'status-' + t.id} className="visually-hidden">Status for {t.title}</label>
                <select id={'status-' + t.id} className="form-select form-select-sm mb-2" value={t.status} onChange={e => setTasks(current => moveTask(current, t.id, e.target.value))}>{statuses.map(s => <option key={s} value={s}>{labels[s]}</option>)}</select>
                <button className="btn btn-outline-danger btn-sm" type="button" onClick={() => setTasks(current => removeTask(current, t.id))}>Remove<span className="visually-hidden"> {t.title}</span></button>
              </div></article>)}
            </div></section>;
        })}
      </div>
    </main>
  );
}

createRoot(document.getElementById('root')).render(<App />);
