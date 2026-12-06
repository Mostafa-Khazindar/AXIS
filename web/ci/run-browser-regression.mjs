import http from 'node:http';
import { readFile } from 'node:fs/promises';
import path from 'node:path';
import { fileURLToPath } from 'node:url';
import { chromium } from 'playwright';

const root = path.resolve(path.dirname(fileURLToPath(import.meta.url)), '..', 'public');
const contentTypes = {
  '.css': 'text/css', '.html': 'text/html', '.js': 'text/javascript',
  '.json': 'application/json', '.mjs': 'text/javascript', '.onnx': 'application/octet-stream',
  '.task': 'application/octet-stream', '.wasm': 'application/wasm'
};

const server = http.createServer(async (request, response) => {
  try {
    const requestPath = decodeURIComponent((request.url || '/').split('?')[0]);
    const relative = requestPath === '/' ? 'index.html' : requestPath.replace(/^\/+/, '');
    const filePath = path.resolve(root, ...relative.split('/'));
    if (!filePath.startsWith(`${root}${path.sep}`)) throw new Error('path traversal');
    const body = await readFile(filePath);
    response.writeHead(200, { 'Content-Type': contentTypes[path.extname(filePath)] || 'application/octet-stream' });
    response.end(body);
  } catch {
    response.writeHead(404);
    response.end('Not found');
  }
});

await new Promise((resolve) => server.listen(0, '127.0.0.1', resolve));
const { port } = server.address();
const browser = await chromium.launch({ headless: true });
const pageErrors = [];
const requestFailures = [];
const page = await browser.newPage();
page.on('pageerror', (error) => pageErrors.push(error.message));
page.on('requestfailed', (request) => requestFailures.push(`${request.url()} — ${request.failure()?.errorText || 'failed'}`));

async function assertPage(pathname, expectedText) {
  await page.goto(`http://127.0.0.1:${port}/${pathname}`, { waitUntil: 'networkidle' });
  await page.waitForFunction((text) => document.title.includes(text) || document.body.innerText.includes(text), expectedText, { timeout: 30000 });
  console.log(`${pathname}: ${expectedText}`);
}

async function assertParticipantNavigation() {
  await page.goto(`http://127.0.0.1:${port}/index.html`, { waitUntil: 'networkidle' });
  await page.locator('[data-enter-mode="participant"]').click();
  await page.waitForFunction(() => document.querySelector('#participantFlowControls') && !document.querySelector('#participantFlowControls').hidden);
  const state = () => page.evaluate(() => ({
    section: document.querySelector('[data-participant-section].active')?.dataset.participantSection,
    step: document.querySelector('#participantFlowStep')?.textContent,
    backDisabled: document.querySelector('#participantBack')?.disabled,
    nextDisabled: document.querySelector('#participantNext')?.disabled,
    dir: document.documentElement.dir,
  }));
  let current = await state();
  if (current.section !== 'introduction' || current.step !== '1 / 5' || !current.backDisabled || current.nextDisabled) throw new Error(`participant intro state invalid: ${JSON.stringify(current)}`);
  await page.locator('#cameraConsent').check();
  for (const expected of [['guide', '2 / 5'], ['practice', '3 / 5'], ['test', '4 / 5']]) {
    await page.locator('#participantNext').click();
    current = await state();
    if (current.section !== expected[0] || current.step !== expected[1]) throw new Error(`participant forward state invalid: ${JSON.stringify(current)}`);
  }
  await page.locator('#participantBack').click();
  current = await state();
  if (current.section !== 'practice' || current.step !== '3 / 5') throw new Error(`participant back state invalid: ${JSON.stringify(current)}`);
  await page.locator('#participantBack').click();
  current = await state();
  if (current.section !== 'guide' || current.step !== '2 / 5') throw new Error(`participant second back state invalid: ${JSON.stringify(current)}`);
  await page.locator('#appView [data-lang-toggle]').click();
  current = await state();
  if (current.dir !== 'rtl') throw new Error(`RTL state invalid: ${JSON.stringify(current)}`);
  await page.locator('#participantBack').click();
  current = await state();
  if (current.section !== 'introduction' || current.step !== '1 / 5') throw new Error(`RTL back state invalid: ${JSON.stringify(current)}`);
  await page.locator('#appView [data-lang-toggle]').click();
  console.log('index.html: participant forward/back and RTL/LTR navigation PASS');
}

async function assertResearcherIsolation() {
  await page.locator('#homeButton').click();
  await page.locator('[data-enter-mode="researcher"]').click();
  for (const section of ['overview', 'hci', 'diagnostic']) {
    await page.locator(`[data-research-section="${section}"]`).click();
    const leaked = await page.evaluate(() => ({
      flowVisible: !document.querySelector('#participantFlowControls')?.hidden,
      testVisible: !document.querySelector('#participantTestSection')?.hidden,
      panelVisible: !document.querySelector('#testPanel')?.hidden,
    }));
    if (leaked.flowVisible || leaked.testVisible || leaked.panelVisible) {
      throw new Error(`Researcher UI leak in ${section}: ${JSON.stringify(leaked)}`);
    }
  }
  console.log('index.html: researcher role isolation PASS');
}

try {
  await assertPage('w3-tests.html', '16 assertions passed');
  await assertPage('participant-flow-tests.html', '10 assertions passed');
  await page.goto(`http://127.0.0.1:${port}/index.html`, { waitUntil: 'networkidle' });
  await page.waitForFunction(() => document.querySelector('#parityStatus')?.textContent?.includes('W1 parity PASS'), null, { timeout: 30000 });
  console.log('index.html: W1 parity PASS');
  await assertParticipantNavigation();
  await assertResearcherIsolation();
  if (pageErrors.length || requestFailures.length) {
    throw new Error(`Browser errors: ${JSON.stringify({ pageErrors, requestFailures })}`);
  }
} finally {
  await browser.close();
  await new Promise((resolve) => server.close(resolve));
}
