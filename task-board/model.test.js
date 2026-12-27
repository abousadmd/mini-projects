import test from 'node:test';
import assert from 'node:assert/strict';
import { addTask, moveTask, removeTask, filterTasks } from './model.js';

test('adds trimmed task without mutating source', () => {
  const tasks = [];
  const result = addTask(tasks, '  Finish report ', '1');
  assert.deepEqual(result, [{id:'1',title:'Finish report',status:'todo'}]);
  assert.equal(tasks.length, 0);
});
test('rejects blank, oversized and duplicate tasks', () => {
  assert.throws(() => addTask([], '  ', '1'));
  assert.throws(() => addTask([], 'a'.repeat(101), '1'));
  assert.throws(() => addTask([{id:'1'}], 'Valid', '1'));
});
test('moves valid tasks and preserves unrelated items', () => {
  const tasks = addTask(addTask([], 'One','1'), 'Two','2');
  const changed = moveTask(tasks, '1', 'done');
  assert.equal(changed[0].status, 'done');
  assert.equal(tasks[0].status, 'todo');
  assert.equal(changed[1], tasks[1]);
  assert.throws(() => moveTask(tasks, '1', 'bad'));
});
test('search and status filters combine', () => {
  let tasks = addTask(addTask([], 'Project notes','1'), 'Notes review','2');
  tasks = moveTask(tasks,'2','done');
  assert.deepEqual(filterTasks(tasks,'  NOTES  ','done').map(t => t.id), ['2']);
  assert.equal(filterTasks(tasks,'other').length,0);
});
test('removes only selected task', () => {
  const tasks = addTask(addTask([], 'A','1'),'B','2');
  assert.deepEqual(removeTask(tasks,'1').map(t=>t.id), ['2']);
  assert.equal(tasks.length,2);
});
