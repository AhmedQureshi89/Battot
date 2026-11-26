// Convert a .glb into web-host-friendly files: <name>.json (glTF, geometry embedded as a base64 data URI)
// plus one .webp per texture. The page decodes the data URI itself (no fetch of data:/blob: URLs needed).
// Usage: node tools/gltf-to-web.mjs in.glb outDir name
// Needs: npm i @gltf-transform/core@4 @gltf-transform/extensions@4
import { NodeIO } from '@gltf-transform/core';
import { ALL_EXTENSIONS } from '@gltf-transform/extensions';
import fs from 'node:fs';
import path from 'node:path';
const [src, outDir, name] = process.argv.slice(2);
const io = new NodeIO().registerExtensions(ALL_EXTENSIONS);
const doc = await io.read(src);
doc.getRoot().listTextures().forEach((t, i) => t.setURI(`${name}_${i}.${t.getMimeType() === 'image/webp' ? 'webp' : t.getMimeType() === 'image/png' ? 'png' : 'jpg'}`));
doc.getRoot().listBuffers().forEach((b, i) => b.setURI(`${name}_${i}.bin`));
const { json, resources } = await io.writeJSON(doc);
for (const b of json.buffers) b.uri = 'data:application/octet-stream;base64,' + Buffer.from(resources[b.uri]).toString('base64');
fs.mkdirSync(outDir, { recursive: true });
for (const [uri, data] of Object.entries(resources)) if (!uri.endsWith('.bin')) fs.writeFileSync(path.join(outDir, uri), data);
fs.writeFileSync(path.join(outDir, `${name}.json`), JSON.stringify(json));
console.log(name, Object.keys(resources).filter(u => !u.endsWith('.bin')).length, 'textures');
