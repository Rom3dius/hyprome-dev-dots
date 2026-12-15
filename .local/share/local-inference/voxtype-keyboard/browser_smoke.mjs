// Run against browser-fixture.html in a dedicated Chromium instance on an
// isolated Wayland compositor, never a browser on the user's desktop:
// WAYLAND_DISPLAY=/path/to/isolated/socket node browser_smoke.mjs /path/to/wtype
// VOXTYPE_TEST_CDP_URL may override the dedicated localhost:9227 endpoint.
import assert from 'node:assert/strict';
import {spawnSync} from 'node:child_process';

const binary = process.argv[2];
assert(binary, 'Pass the private dictation wtype binary');
const base = process.env.VOXTYPE_TEST_CDP_URL || 'http://127.0.0.1:9227';
const targets = await (await fetch(`${base}/json`)).json();
const target = targets.find(t => t.type === 'page' && t.url.endsWith('/browser-fixture.html'));
assert(target, 'Open the isolated browser-fixture.html first');
const ws = new WebSocket(target.webSocketDebuggerUrl);
await new Promise((resolve, reject) => { ws.onopen = resolve; ws.onerror = reject; });
let sequence = 0;
const pending = new Map();
ws.onmessage = event => {
  const message = JSON.parse(event.data);
  if (message.id) {
    pending.get(message.id)?.(message);
    pending.delete(message.id);
  }
};
async function evaluate(expression) {
  const id = ++sequence;
  const reply = await new Promise(resolve => {
    pending.set(id, resolve);
    ws.send(JSON.stringify({id, method: 'Runtime.evaluate', params: {expression, returnByValue: true}}));
  });
  assert(!reply.error && !reply.result.exceptionDetails, JSON.stringify(reply));
  return reply.result.result.value;
}
async function type(...args) {
  const result = spawnSync(binary, args, {encoding: 'utf8'});
  assert.equal(result.status, 0, result.stderr);
  await new Promise(resolve => setTimeout(resolve, 100));
}
try {
  for (const surface of ['input', 'editor']) {
    const value = surface === 'input' ? 'value' : 'textContent';
    for (const chunks of [['hello', ' world', ' again.'], ['a b c'], ['abcdefghijklm?XYZ']]) {
      await evaluate(`${surface}.${value}='';${surface}.focus();window.keyEvents=[];`);
      for (const text of chunks) await type('--', text);
      assert.equal(await evaluate(`${surface}.${value}`), chunks.join(''));
      const events = await evaluate('window.keyEvents');
      assert(!events.some(e => ['Escape', 'Backspace', 'Tab', 'Enter', 'ControlLeft', 'ShiftLeft'].includes(e.code)), JSON.stringify(events));
    }
    console.log(`PASS: ${surface} preserves spaces and punctuation across live updates`);
  }
  const paragraph = 'The quick brown fox jumps over the lazy dog. '.repeat(20);
  await evaluate("input.value='';input.focus();window.keyEvents=[];");
  await type('--', paragraph);
  assert.equal(await evaluate('input.value'), paragraph);
  console.log('PASS: rapid typing preserves a complete paragraph without an extra pre-type delay');
  await evaluate("input.value='';input.focus();window.keyEvents=[];");
  await type('--', 'turn on the lamp');
  await type(...Array.from({length: 5}, () => ['-k', 'BackSpace']).flat());
  await type('--', ' light');
  await type(...Array.from({length: 6}, () => ['-k', 'BackSpace']).flat());
  await type('--', ' desk lamp');
  assert.equal(await evaluate('input.value'), 'turn on the desk lamp');
  const corrections = (await evaluate('window.keyEvents')).filter(e => e.key === 'Backspace');
  assert.equal(corrections.length, 11);
  assert(corrections.every(e => e.code === 'Backspace'));
  await type('-k', 'Return');
  assert.equal(await evaluate('input.value'), 'turn on the desk lamp\n');
  assert.deepEqual((await evaluate('window.keyEvents')).at(-1), {key: 'Enter', code: 'Enter', shift: false});
  await type('-M', 'shift', '-k', 'Return', '-m', 'shift');
  assert.equal(await evaluate('input.value'), 'turn on the desk lamp\n\n');
  assert.deepEqual((await evaluate('window.keyEvents')).at(-1), {key: 'Enter', code: 'Enter', shift: true});
  console.log('PASS: successive revisions delete the exact suffix; Enter and Shift+Enter keep their physical keycodes');
} finally {
  ws.close();
}
