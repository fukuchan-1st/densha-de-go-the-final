import {cpSync, existsSync, mkdirSync, readFileSync, readdirSync, realpathSync, rmSync, writeFileSync} from 'node:fs';
import {isAbsolute, join, relative, resolve, sep} from 'node:path';
import {fileURLToPath} from 'node:url';
import {gzipSync} from 'node:zlib';

const root = realpathSync(fileURLToPath(new URL('../', import.meta.url)));
const source = join(root, 'dist');
const buildDirectory = join(root, '.output');
mkdirSync(buildDirectory, {recursive: true});
const output = join(buildDirectory, 'public');

const existing = existsSync(output) ? realpathSync(output) : resolve(realpathSync(buildDirectory), 'public');
const outputPath = relative(root, existing);
if (isAbsolute(outputPath) || outputPath !== '.output' + sep + 'public') {
 throw new Error('The Sites build directory must stay inside the project');
}
rmSync(output, {force: true, recursive: true});
mkdirSync(output, {recursive: true});
const localRtm = join(source, 'assets', 'opposing', 'local-rtm');
cpSync(source, output, {recursive: true, filter: file => file !== localRtm});

// Preserve the JSON byte for byte. The game accepts both plain and gzip assets.
const data = join(output, 'assets', 'final');
for (const name of readdirSync(data)) {
 if (!name.endsWith('-route.json') && !['vehicle-recipes.json', 'tobu118-bve2-profile.json'].includes(name)) continue;
 const file = join(data, name);
 const bytes = readFileSync(file);
 if (bytes.length >= 75000) writeFileSync(file, gzipSync(bytes, {level: 9}));
}

// Redirect identical recordings to the shared file in the packaged train packs.
const packs = join(data, 'vehicles');
const manifestFile = join(packs, 'manifest.json');
const manifest = JSON.parse(readFileSync(manifestFile, 'utf8'));
const sourceTrain = 'e353';
const sharedTrain = 'e257-5000';
const isRecording = file => /^\d+\.mp3$/.test(file);
const sourceFiles = Object.values(manifest.trains[sourceTrain])
 .map(asset => asset.file)
 .filter(isRecording);
const recordings = new Map(sourceFiles.map(file => [file, readFileSync(join(packs, sourceTrain, file))]));
const replacements = new Map();
for (const asset of Object.values(manifest.trains[sharedTrain])) {
 const file = asset.file;
 if (!isRecording(file)) continue;
 if (!replacements.has(file)) {
  const original = readFileSync(join(packs, sharedTrain, file));
  const identical = [...recordings].find(([, bytes]) => bytes.equals(original));
  replacements.set(file, identical?.[0]);
 }
 const replacement = replacements.get(file);
 if (replacement) asset.file = '../' + sourceTrain + '/' + replacement;
}
for (const [file, replacement] of replacements) {
 if (replacement) rmSync(join(packs, sharedTrain, file));
}
writeFileSync(manifestFile, JSON.stringify(manifest) + '\n');
