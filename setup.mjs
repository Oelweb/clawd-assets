// node setup.mjs            adds the hooks to the Claude Code user settings (safe to run again)
// node setup.mjs uninstall  removes them
import { copyFileSync, existsSync, mkdirSync, readFileSync, writeFileSync } from 'node:fs';
import { homedir } from 'node:os';
import { join } from 'node:path';
import { fileURLToPath } from 'node:url';

const dir = process.env.CLAUDE_CONFIG_DIR || join(homedir(), '.claude');
const file = join(dir, 'settings.json');
const script = fileURLToPath(new URL('clawd.mjs', import.meta.url)).replaceAll('\\', '/');
const EVENTS = ['SessionStart', 'UserPromptSubmit', 'PreToolUse', 'PostToolUse', 'PostToolUseFailure',
  'Notification', 'Stop', 'StopFailure', 'SessionEnd'];

// Invalid JSON throws here, before anything is written.
const settings = existsSync(file) ? JSON.parse(readFileSync(file, 'utf8').replace(/^\uFEFF/, '')) : {};
const hooks = settings.hooks ??= {};

for (const event of Object.keys(hooks)) {
  hooks[event] = hooks[event]
    .map((g) => ({ ...g, hooks: g.hooks.filter((h) => !/clawd\.mjs"? hook$/.test(h.command ?? '')) }))
    .filter((g) => g.hooks.length);
  if (!hooks[event].length) delete hooks[event];
}
const uninstall = process.argv[2] === 'uninstall';
if (!uninstall) {
  for (const event of EVENTS) {
    const hook = { type: 'command', command: `node "${script}" hook` };
    if (event.includes('ToolUse')) hook.async = true;
    (hooks[event] ??= []).push({ matcher: '', hooks: [hook] });
  }
}

mkdirSync(dir, { recursive: true });
if (existsSync(file)) copyFileSync(file, `${file}.clawd-backup`);
writeFileSync(file, JSON.stringify(settings, null, 2) + '\n');
console.log(`${uninstall ? 'Removed from' : 'Installed in'} ${file}`);
