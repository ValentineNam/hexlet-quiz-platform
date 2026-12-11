// Actual installed Google Chrome, headless CDP; isolated profile and loopback only.
import { spawn, execFileSync } from 'node:child_process';
import { mkdtemp, readFile, writeFile, rm } from 'node:fs/promises';
import { tmpdir } from 'node:os';
import { join } from 'node:path';
import assert from 'node:assert/strict';
const [webPort, apiPort, container, output, date] = process.argv.slice(2);
assert(/^quiz009-[a-f0-9]+$/.test(container), 'Only own 009 container');
// The Python supervisor owns this profile when it may forcibly stop the driver.
const externalProfile = process.env.QUIZ_DIAGNOSTIC_CHROME_PROFILE;
const profile =
  externalProfile ?? (await mkdtemp(join(tmpdir(), 'quiz009-chrome-')));
const chrome = spawn(
  '/Applications/Google Chrome.app/Contents/MacOS/Google Chrome',
  [
    '--headless=new',
    '--no-first-run',
    '--no-default-browser-check',
    '--remote-debugging-address=127.0.0.1',
    '--remote-debugging-port=0',
    `--user-data-dir=${profile}`,
    'about:blank',
  ],
  { stdio: 'ignore' },
);
let ws;
const report = {
  date,
  mode: 'Installed Google Chrome, headless CDP; not manual visual inspection',
  checks: [],
  widths: [],
  completed: false,
};
const sleep = (ms) => new Promise((r) => setTimeout(r, ms));
const pending = new Map();
let counter = 0;
const requests = [];
let databaseStopped = false;
const exited = new Promise((resolve) => chrome.once('exit', resolve));
function call(method, params = {}) {
  const id = ++counter;
  return new Promise((resolve, reject) => {
    const timer = setTimeout(() => {
      pending.delete(id);
      reject(new Error(`CDP timeout ${method}`));
    }, 8000);
    pending.set(id, {
      resolve: (value) => {
        clearTimeout(timer);
        resolve(value);
      },
      reject,
    });
    ws.send(JSON.stringify({ id, method, params }));
  });
}
async function evaluate(expression) {
  const value = await call('Runtime.evaluate', {
    expression,
    awaitPromise: true,
    returnByValue: true,
  });
  if (value.exceptionDetails)
    throw new Error(JSON.stringify(value.exceptionDetails));
  return value.result.value;
}
async function until(expression) {
  for (let i = 0; i < 100; i++) {
    if (await evaluate(expression)) return;
    await sleep(50);
  }
  throw new Error(`Condition not met: ${expression}`);
}
async function click(text) {
  await evaluate(
    `(() => { const b = [...document.querySelectorAll('button')].find(b => b.textContent.trim() === ${JSON.stringify(text)}); if(!b) throw Error('Button missing'); b.click(); })()`,
  );
  await sleep(80);
}
async function fill(label, value) {
  await evaluate(
    `(() => { const l = [...document.querySelectorAll('label')].find(l => l.textContent.trim().startsWith(${JSON.stringify(label)})); const el=l?.querySelector('input,textarea'); if(!el)throw Error('Field missing'); Object.getOwnPropertyDescriptor(el.tagName==='TEXTAREA'?HTMLTextAreaElement.prototype:HTMLInputElement.prototype,'value').set.call(el,${JSON.stringify(value)}); el.dispatchEvent(new Event('input',{bubbles:true})); })()`,
  );
  await sleep(40);
}
try {
  let port;
  for (let i = 0; i < 100; i++) {
    try {
      port = (
        await readFile(join(profile, 'DevToolsActivePort'), 'utf8')
      ).split('\n')[0];
      break;
    } catch {
      await sleep(50);
    }
  }
  assert(port, 'Chrome debugging port');
  const pages = await (
    await fetch(`http://127.0.0.1:${port}/json/list`)
  ).json();
  ws = new WebSocket(pages.find((p) => p.type === 'page').webSocketDebuggerUrl);
  await new Promise((resolve, reject) => {
    ws.onopen = resolve;
    ws.onerror = reject;
  });
  ws.onmessage = ({ data }) => {
    const msg = JSON.parse(data);
    if (msg.id && pending.has(msg.id)) {
      const p = pending.get(msg.id);
      pending.delete(msg.id);
      if (msg.error) p.reject(new Error(JSON.stringify(msg.error)));
      else p.resolve(msg.result);
    }
    if (
      msg.method === 'Network.requestWillBeSent' &&
      msg.params.request.url.includes('/api/quizzes')
    )
      requests.push({
        method: msg.params.request.method,
        url: msg.params.request.url,
      });
  };
  await call('Page.enable');
  await call('Runtime.enable');
  await call('Network.enable');
  report.version = await call('Browser.getVersion');
  await call('Emulation.setDeviceMetricsOverride', {
    width: 1280,
    height: 900,
    deviceScaleFactor: 1,
    mobile: false,
  });
  await call('Page.navigate', { url: `http://127.0.0.1:${webPort}` });
  await until("document.querySelectorAll('.mode-nav button').length===2");
  await click('Создать и посмотреть квиз');
  await fill('Название квиза', 'PM04 009 Chrome synthetic');
  await fill('Описание квиза', 'Synthetic operational verification');
  await fill('Текст вопроса 1', 'Which option is first?');
  for (let i = 1; i <= 4; i++)
    await fill(`Вариант ${i} вопроса 1`, `Synthetic option ${i}`);
  await click('Сохранить квиз');
  await until("!!document.querySelector('.saved-id p')");
  const id = await evaluate(
    "document.querySelector('.saved-id p').textContent",
  );
  assert.match(id, /^[0-9a-f-]{36}$/i);
  report.savedId = id;
  await sleep(300);
  assert.equal(requests.filter((r) => r.method === 'POST').length, 1);
  report.checks.push('Create via editor: exactly one POST, saved UUID shown');
  await click('Получить квиз');
  await until("!!document.querySelector('.public-quiz')");
  const dto = await (
    await fetch(`http://127.0.0.1:${apiPort}/quizzes/${id}`)
  ).json();
  assert(!JSON.stringify(dto).includes('isCorrect'));
  assert.equal(dto.title, 'PM04 009 Chrome synthetic');
  assert.equal(
    await evaluate(
      "document.querySelector('.public-quiz').querySelectorAll('input').length",
    ),
    0,
  );
  report.checks.push(
    'Public GET displayed, no correctness field or selection controls',
  );
  for (const width of [320, 375, 430, 768, 1280]) {
    await call('Emulation.setDeviceMetricsOverride', {
      width,
      height: 900,
      deviceScaleFactor: 1,
      mobile: false,
    });
    await evaluate('window.scrollTo(0,0)');
    await sleep(80);
    const sizes = await evaluate(
      '({ viewport:innerWidth, scroll:document.documentElement.scrollWidth })',
    );
    report.widths.push({ width, ...sizes });
    assert(sizes.scroll <= sizes.viewport, 'Horizontal overflow');
    if ([375, 1280].includes(width)) {
      const screenshot = await call('Page.captureScreenshot', {
        format: 'png',
        captureBeyondViewport: true,
      });
      await writeFile(
        join(output, `009-chrome-${width}-${date}.png`),
        Buffer.from(screenshot.data, 'base64'),
      );
    }
  }
  execFileSync('docker', ['stop', '--timeout', '2', container], {
    stdio: 'ignore',
    timeout: 8000,
  });
  databaseStopped = true;
  await click('Получить квиз');
  await until("document.body.innerText.includes('временно недоступен')");
  report.checks.push('Stopped DB: UI displays temporary server unavailability');
  execFileSync('docker', ['start', container], {
    stdio: 'ignore',
    timeout: 8000,
  });
  databaseStopped = false;
  for (let i = 0; i < 60; i++) {
    const r = await fetch(`http://127.0.0.1:${apiPort}/ready`);
    if (r.status === 200) break;
    await sleep(100);
  }
  await click('Получить квиз');
  await until("!!document.querySelector('.public-quiz')");
  assert.equal(requests.filter((r) => r.method === 'POST').length, 1);
  report.checks.push(
    'Same API/page recovered; saved quiz reloads; no automatic repeat POST',
  );
  report.postCount = requests.filter((r) => r.method === 'POST').length;
  report.completed = true;
} catch (error) {
  report.error = String(error);
  process.exitCode = 1;
} finally {
  if (databaseStopped)
    execFileSync('docker', ['start', container], {
      stdio: 'ignore',
      timeout: 8000,
    });
  ws?.close();
  if (chrome.exitCode === null && chrome.signalCode === null)
    chrome.kill('SIGTERM');
  await Promise.race([exited, sleep(2000)]);
  if (chrome.exitCode === null && chrome.signalCode === null) {
    chrome.kill('SIGKILL');
    await exited;
  }
  if (!externalProfile) await rm(profile, { recursive: true, force: true });
  await writeFile(
    join(output, '009-browser-results.json'),
    JSON.stringify(report, null, 2) + '\n',
  );
  console.log(JSON.stringify(report));
}
