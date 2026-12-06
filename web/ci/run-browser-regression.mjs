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

try {
  await assertPage('w3-tests.html', '8 assertions passed');
  await assertPage('participant-flow-tests.html', '10 assertions passed');
  await page.goto(`http://127.0.0.1:${port}/index.html`, { waitUntil: 'networkidle' });
  await page.waitForFunction(() => document.querySelector('#parityStatus')?.textContent?.includes('W1 parity PASS'), null, { timeout: 30000 });
  console.log('index.html: W1 parity PASS');
  if (pageErrors.length || requestFailures.length) {
    throw new Error(`Browser errors: ${JSON.stringify({ pageErrors, requestFailures })}`);
  }
} finally {
  await browser.close();
  await new Promise((resolve) => server.close(resolve));
}
