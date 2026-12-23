// Clawd Discord presence for Claude Code.
//   node clawd.mjs hook             called by the Claude Code hooks, event JSON on stdin
//   node clawd.mjs daemon '<json>'  started by the first hook, exits when no session is left
import net from 'node:net';
import { spawn } from 'node:child_process';
import { readFileSync, unlinkSync } from 'node:fs';
import { tmpdir } from 'node:os';
import { basename, dirname, win32 } from 'node:path';
import { fileURLToPath } from 'node:url';

const CLIENT_ID = '1506443909406920948';
const IMAGES = 'https://raw.githubusercontent.com/Oelweb/clawd-assets/main/3d/';
const WIN = process.platform === 'win32';
const PIPE = WIN ? '\\\\.\\pipe\\clawd-presence' : `${tmpdir()}/clawd-presence-${process.getuid()}.sock`;
const DISCORD = WIN ? '\\\\?\\pipe\\discord-ipc-' : `${process.env.XDG_RUNTIME_DIR || tmpdir()}/discord-ipc-`;
const FILE = fileURLToPath(import.meta.url);

const TICK = 4000; // Discord allows 5 updates per 20 s
const NAP_AFTER = 60_000; // finished -> sleeping
const GONE_AFTER = 10 * 60_000; // finished and untouched -> hide
const LOST_AFTER = 45 * 60_000; // no SessionEnd (crash) -> hide

const LABEL = {
  thinking: 'Thinking', coding: 'Writing code', running: 'Running commands', searching: 'Looking around',
  waiting: 'Waiting for me', done: 'Done!', sleeping: 'Sleeping',
};

function toolStatus(tool = '') {
  if (/^(Edit|Write|NotebookEdit|MultiEdit)$/.test(tool)) return 'coding';
  if (/^(Read|Grep|Glob|WebSearch|WebFetch|ToolSearch)$/.test(tool)) return 'searching';
  if (/^(AskUserQuestion|ExitPlanMode)$/.test(tool)) return 'waiting';
  return 'running';
}

/** Applies one hook event to the session map. */
export function apply(sessions, e) {
  if (e.event === 'SessionEnd') return sessions.delete(e.id);
  const old = sessions.get(e.id);
  if (old && e.ts < old.ts) return; // async hooks can arrive out of order
  const s = { start: e.ts, ...old, ts: e.ts, file: '' };
  if (e.cwd) s.project ??= win32.basename(e.cwd);
  switch (e.event) {
    case 'SessionStart': s.status ??= 'sleeping'; break;
    case 'PreToolUse': s.status = toolStatus(e.tool); s.file = e.file ?? ''; break;
    case 'Notification': s.status = e.kind === 'permission_prompt' ? 'waiting' : s.status ?? 'sleeping'; break;
    case 'Stop': case 'StopFailure': s.status = 'done'; break;
    default: s.status = 'thinking';
  }
  sessions.set(e.id, s);
}

/** Drops dead sessions and returns the Discord activity of the most recent one, or null. */
export function view(sessions, now) {
  let top;
  for (const [id, s] of sessions) {
    const resting = s.status === 'done' || s.status === 'sleeping';
    if (now - s.ts > (resting ? GONE_AFTER : LOST_AFTER)) sessions.delete(id);
    else if (!top || s.ts > top.ts) top = s;
  }
  if (!top) return null;
  const status = top.status === 'done' && now - top.ts > NAP_AFTER ? 'sleeping' : top.status;
  return {
    name: 'Claude Code',
    type: 0,
    details: LABEL[status],
    state: [top.project, top.file].filter(Boolean).join(' · ').slice(0, 128) || undefined,
    timestamps: { start: top.start },
    assets: { large_image: `${IMAGES}${status}.gif?v=1`, large_text: `Clawd · ${LABEL[status]}` },
  };
}

function send(event) {
  return new Promise((ok, fail) => {
    const c = net.connect(PIPE, () => c.end(JSON.stringify(event)));
    c.on('close', ok);
    c.on('error', fail);
  });
}

async function hook() {
  const ts = Math.round(performance.timeOrigin);
  const i = JSON.parse(readFileSync(0, 'utf8'));
  const path = i.tool_input?.file_path;
  const event = {
    ts, id: i.session_id, event: i.hook_event_name, cwd: i.cwd, tool: i.tool_name, kind: i.notification_type,
    file: typeof path === 'string' ? win32.basename(path) : undefined,
  };
  try {
    await send(event);
  } catch {
    if (event.event === 'SessionEnd') return;
    spawn(process.execPath, [FILE, 'daemon', JSON.stringify(event)],
      { detached: true, stdio: 'ignore', windowsHide: true, cwd: dirname(FILE) }).unref();
  }
}

function daemon(first) {
  const sessions = new Map();
  apply(sessions, first);

  let discord = null, ready = false, shown = '';
  const write = (op, data) => {
    const body = Buffer.from(JSON.stringify(data));
    const head = Buffer.alloc(8);
    head.writeUInt32LE(op, 0);
    head.writeUInt32LE(body.length, 4);
    discord.write(Buffer.concat([head, body]));
  };

  function connect(n = 0) {
    if (n > 9) { discord = null; return; } // Discord is closed, the next tick tries again
    let buf = Buffer.alloc(0), opened = false;
    discord = net.connect(DISCORD + n, () => { opened = true; write(0, { v: 1, client_id: CLIENT_ID }); });
    discord.on('data', (d) => {
      buf = Buffer.concat([buf, d]);
      while (buf.length >= 8 && buf.length >= 8 + buf.readUInt32LE(4)) {
        const op = buf.readUInt32LE(0), end = 8 + buf.readUInt32LE(4);
        const msg = JSON.parse(buf.subarray(8, end));
        buf = buf.subarray(end);
        if (process.env.CLAWD_DEBUG) console.log(op, JSON.stringify(msg));
        if (op === 3) write(4, msg);
        if (msg.evt === 'READY') { ready = true; tick(); }
      }
    });
    discord.on('error', () => {});
    discord.on('close', () => { ready = false; shown = ''; if (opened) discord = null; else connect(n + 1); });
  }

  function tick() {
    const activity = view(sessions, Date.now());
    if (!activity) process.exit(); // closing the pipe clears the presence
    if (!discord) return connect();
    const json = JSON.stringify(activity);
    if (!ready || json === shown) return;
    shown = json;
    write(1, { cmd: 'SET_ACTIVITY', args: { pid: process.pid, activity }, nonce: String(Date.now()) });
  }

  let retried = false;
  const server = net.createServer((c) => {
    let s = '';
    c.on('data', (d) => { s += d; });
    c.on('end', () => { try { apply(sessions, JSON.parse(s)); } catch { /* not from our hook */ } });
    c.on('error', () => {});
  });
  server.on('error', () => send(first).then(() => process.exit(), () => { // another daemon was faster ...
    if (WIN || retried) process.exit(1);
    retried = true; // ... or a killed one left its socket file behind
    unlinkSync(PIPE);
    server.listen(PIPE);
  }));
  server.listen(PIPE, () => { connect(); setInterval(tick, TICK); });
}

if (basename(process.argv[1] ?? '') === 'clawd.mjs') {
  if (process.argv[2] === 'daemon') daemon(JSON.parse(process.argv[3]));
  else hook().catch(() => {}); // presence must never disturb Claude Code
}
