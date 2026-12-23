import assert from 'node:assert/strict';
import { execFileSync } from 'node:child_process';
import { mkdtempSync, readFileSync, writeFileSync } from 'node:fs';
import { tmpdir } from 'node:os';
import { join } from 'node:path';
import test from 'node:test';

test('setup keeps foreign settings, is repeatable and can be undone', () => {
  const dir = mkdtempSync(join(tmpdir(), 'clawd-'));
  const file = join(dir, 'settings.json');
  const run = (...a) => {
    execFileSync(process.execPath, ['setup.mjs', ...a], { cwd: import.meta.dirname, env: { ...process.env, CLAUDE_CONFIG_DIR: dir } });
    return JSON.parse(readFileSync(file, 'utf8'));
  };
  const mine = { model: 'x', hooks: { Stop: [{ matcher: '', hooks: [{ type: 'command', command: 'other' }] }] } };

  assert.equal(run().hooks.Stop.length, 1); // no settings file yet
  writeFileSync(file, JSON.stringify(mine));
  run();
  const s = run();
  assert.equal(s.hooks.Stop.length, 2);
  assert.equal(s.hooks.PreToolUse.length, 1);
  assert.deepEqual(run('uninstall'), mine);

  writeFileSync(file, '{broken');
  assert.throws(() => run());
  assert.equal(readFileSync(file, 'utf8'), '{broken');
});
