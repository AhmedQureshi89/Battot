// Shrink a glTF model for the web: strip demo lights/cameras, dedupe, resize textures to 1024 px WebP.
// Usage: node tools/optimize-model.mjs in.glb out.glb [maxTextureSize]
// Needs: npm i @gltf-transform/core@4 @gltf-transform/extensions@4 @gltf-transform/functions@4 sharp@0.33.5
import { NodeIO } from '@gltf-transform/core';
import { ALL_EXTENSIONS } from '@gltf-transform/extensions';
import { dedup, prune, textureCompress, weld } from '@gltf-transform/functions';
import sharp from 'sharp';
const io = new NodeIO().registerExtensions(ALL_EXTENSIONS);
const [src, dst, max = '1024'] = process.argv.slice(2);
const doc = await io.read(src);
const root = doc.getRoot();
// strip demo lights and cameras shipped with the sample scenes
for (const n of root.listNodes()) { n.setExtension('KHR_lights_punctual', null); if (n.getCamera()) n.setCamera(null); }
for (const e of root.listExtensionsUsed()) if (e.extensionName === 'KHR_lights_punctual') e.dispose();
await doc.transform(dedup(), prune(), textureCompress({ encoder: sharp, targetFormat: 'webp', resize: [+max, +max], quality: 85 }));
await io.write(dst, doc);
