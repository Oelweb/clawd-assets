import assert from 'node:assert/strict';
import test from 'node:test';
import { apply, view } from './clawd.mjs';

test('session lifecycle', () => {
  const m = new Map();
  const ev = (ts, event, x) => apply(m, { id: 'a', cwd: 'C:\\x\\proj', ts, event, ...x });
  const label = (now) => view(m, now)?.details;

  ev(1, 'SessionStart');
  assert.equal(label(2), 'Sleeping');
  ev(3, 'UserPromptSubmit');
  assert.equal(label(4), 'Thinking');
  ev(5, 'PreToolUse', { tool: 'Edit', file: 'a.js' });
  assert.equal(view(m, 6).state, 'proj · a.js');
  assert.equal(label(6), 'Writing code');
  ev(7, 'Notification', { kind: 'permission_prompt' });
  assert.equal(label(8), 'Waiting for me');
  ev(10, 'Stop');
  ev(9, 'PostToolUse'); // late async hook
  assert.equal(label(11), 'Done!');
  assert.equal(label(70_000), 'Sleeping');
  apply(m, { id: 'b', ts: 80_000, event: 'PreToolUse', tool: 'Bash' });
  assert.equal(label(80_001), 'Running commands');
  apply(m, { id: 'b', event: 'SessionEnd' });
  assert.equal(label(80_002), 'Sleeping');
  assert.equal(view(m, 10 + 11 * 60_000), null);
});
