import { cp, mkdir, readdir, rm, stat } from 'node:fs/promises';
import path from 'node:path';
import { fileURLToPath } from 'node:url';

const here = path.dirname(fileURLToPath(import.meta.url));
const sourceRoot = path.resolve(here, '..', 'public');
const outputRoot = path.resolve(here, 'out');

const allowFiles = [
  'index.html', 'app.js', 'consent-state.js', 'feature-contract.js',
  'interaction-controller.js', 'preview-copy.js', 'styles.css',
  'ui.js',
  'gesture_recognizer.task', 'models/gesture_model.onnx',
  'mediapipe/vision_bundle.mjs', 'mediapipe/LICENSE', 'mediapipe/NOTICE',
  'mediapipe/wasm/vision_wasm_internal.js',
  'mediapipe/wasm/vision_wasm_internal.wasm',
  'mediapipe/wasm/vision_wasm_module_internal.js',
  'mediapipe/wasm/vision_wasm_module_internal.wasm',
  'w1/fixtures.json', 'w1/reference.json'
];

const allowDirectories = ['onnx'];

function safeRelative(relativePath) {
  const normalized = path.posix.normalize(relativePath.replaceAll('\\', '/'));
  if (normalized.startsWith('../') || normalized === '..' || path.posix.isAbsolute(normalized)) {
    throw new Error(`Unsafe deployment path: ${relativePath}`);
  }
  return normalized;
}

async function copyRelative(relativePath) {
  const safePath = safeRelative(relativePath);
  const source = path.resolve(sourceRoot, ...safePath.split('/'));
  const destination = path.resolve(outputRoot, ...safePath.split('/'));
  if (!destination.startsWith(`${outputRoot}${path.sep}`)) {
    throw new Error(`Destination escaped output root: ${relativePath}`);
  }
  const sourceInfo = await stat(source);
  if (!sourceInfo.isFile()) throw new Error(`Allowlisted path is not a file: ${relativePath}`);
  await mkdir(path.dirname(destination), { recursive: true });
  await cp(source, destination);
}

await rm(outputRoot, { recursive: true, force: true });
await mkdir(outputRoot, { recursive: true });

for (const relativePath of allowFiles) await copyRelative(relativePath);

for (const directory of allowDirectories) {
  const safeDirectory = safeRelative(directory);
  const sourceDirectory = path.resolve(sourceRoot, ...safeDirectory.split('/'));
  const files = await readdir(sourceDirectory, { withFileTypes: true });
  for (const entry of files) {
    if (!entry.isFile()) throw new Error(`Unexpected nested entry in ${directory}: ${entry.name}`);
    await copyRelative(`${safeDirectory}/${entry.name}`);
  }
}

const unexpected = [];
async function scan(relative = '') {
  const segments = relative ? relative.split('/') : [];
  const directory = path.resolve(outputRoot, ...segments);
  for (const entry of await readdir(directory, { withFileTypes: true })) {
    const child = relative ? `${relative}/${entry.name}` : entry.name;
    if (entry.isDirectory()) await scan(child);
    else if (!allowFiles.includes(child) && !child.startsWith('onnx/')) unexpected.push(child);
  }
}
await scan();
if (unexpected.length) throw new Error(`Unexpected generated files: ${unexpected.join(', ')}`);

console.log(`Sanitized AXIS Web preview written to ${outputRoot}`);
console.log(`Allowlisted files: ${allowFiles.length} plus ${allowDirectories.length} runtime directory`);
