// Decode Tevy EXT_meshopt_compression GLBs into self-contained, untextured GLBs.
// Textures are replaced by Rivet's procedural vehicle materials at render time.
const fs = require('node:fs');

async function decode(source, destination) {
  const {MeshoptDecoder} = require('meshoptimizer');
  await MeshoptDecoder.ready;
  const file = fs.readFileSync(source);
  const jsonLength = file.readUInt32LE(12);
  const doc = JSON.parse(file.subarray(20, 20 + jsonLength));
  const bin = file.subarray(28 + jsonLength);
  const out = Buffer.alloc(doc.buffers[1].byteLength);
  const oldViews = doc.bufferViews;
  const kept = oldViews.map((view, index) => [view, index]).filter(([view]) =>
    view.extensions && view.extensions.EXT_meshopt_compression
  );
  const views = kept.map(([view]) => view);
  const viewMap = new Map(kept.map(([, index], next) => [index, next]));
  for (const view of views) {
    const q = view.extensions.EXT_meshopt_compression;
    if (view.buffer !== 1 || q.buffer !== 0 || q.count * q.byteStride !== view.byteLength) {
      throw Error('unexpected Tevy source layout');
    }
    const offset = view.byteOffset || 0;
    MeshoptDecoder.decodeGltfBuffer(
      out.subarray(offset, offset + view.byteLength), q.count, q.byteStride,
      bin.subarray(q.byteOffset, q.byteOffset + q.byteLength), q.mode, q.filter || 'NONE'
    );
    delete view.extensions;
    view.buffer = 0;
  }
  const meshAccessors = new Set();
  for (const mesh of doc.meshes) for (const primitive of mesh.primitives) {
    meshAccessors.add(primitive.indices);
    for (const index of Object.values(primitive.attributes)) meshAccessors.add(index);
  }
  const usedAccessors = [...meshAccessors].sort((a, b) => a - b);
  const accessorMap = new Map(usedAccessors.map((index, next) => [index, next]));
  for (const index of usedAccessors) {
    const accessor = doc.accessors[index];
    if (!viewMap.has(accessor.bufferView) || accessor.sparse) throw Error('unexpected Tevy mesh accessor');
    accessor.bufferView = viewMap.get(accessor.bufferView);
  }
  for (const mesh of doc.meshes) for (const primitive of mesh.primitives) {
    primitive.indices = accessorMap.get(primitive.indices);
    for (const [semantic, index] of Object.entries(primitive.attributes)) {
      primitive.attributes[semantic] = accessorMap.get(index);
    }
  }
  doc.accessors = usedAccessors.map(index => doc.accessors[index]);
  delete doc.animations;
  delete doc.skins;
  for (const node of doc.nodes) delete node.skin;
  delete doc.images;
  delete doc.textures;
  delete doc.samplers;
  for (const material of doc.materials || []) {
    delete material.normalTexture;
    delete material.occlusionTexture;
    if (material.pbrMetallicRoughness) delete material.pbrMetallicRoughness.baseColorTexture;
  }
  for (const key of ['extensionsRequired', 'extensionsUsed']) {
    doc[key] = (doc[key] || []).filter(x => !['EXT_meshopt_compression', 'KHR_texture_basisu'].includes(x));
  }
  doc.buffers = [{byteLength: out.length}];
  doc.bufferViews = views;
  const json = Buffer.from(JSON.stringify(doc));
  const padded = Buffer.alloc((json.length + 3) & ~3, 32);
  json.copy(padded);
  const words = (...values) => Buffer.from(new Uint32Array(values).buffer);
  fs.writeFileSync(destination, Buffer.concat([
    words(0x46546c67, 2, 28 + padded.length + out.length, padded.length, 0x4e4f534a),
    padded, words(out.length, 0x004e4942), out
  ]));
}

decode(process.argv[2], process.argv[3]).catch(error => {
  console.error(error);
  process.exitCode = 1;
});
