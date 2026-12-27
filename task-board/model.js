export const statuses = ['todo', 'doing', 'done'];
export function addTask(tasks, title, id) {
  if (typeof title !== 'string') throw new Error('Enter a task title.');
  const clean = title.trim();
  if (!clean || clean.length > 100) throw new Error('Use a title of 1–100 characters.');
  if (typeof id !== 'string' || !id || tasks.some(t => t.id === id)) throw new Error('Invalid task ID.');
  return [...tasks, { id, title: clean, status: 'todo' }];
}
export function moveTask(tasks, id, status) {
  if (!statuses.includes(status)) throw new Error('Invalid status.');
  return tasks.map(t => t.id === id ? { ...t, status } : t);
}
export function removeTask(tasks, id) {
  return tasks.filter(t => t.id !== id);
}
export function filterTasks(tasks, query = '', status = 'all') {
  const search = query.trim().toLowerCase();
  return tasks.filter(t => (status === 'all' || t.status === status) && t.title.toLowerCase().includes(search));
}
