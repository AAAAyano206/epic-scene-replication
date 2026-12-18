// Usage: node decode.js pickup.glb pickup-legacy.glb with meshoptimizer 1.3.0 installed.
// Cycles computes occlusion at render time. The tire uses a procedural surface.
const fs=require('node:fs')
async function decode(source,destination){
  const {MeshoptDecoder}=require('meshoptimizer')
  await MeshoptDecoder.ready
  const file=fs.readFileSync(source),len=file.readUInt32LE(12)
  const doc=JSON.parse(file.subarray(20,20+len)),bin=file.subarray(28+len)
  const out=Buffer.alloc(doc.buffers[1].byteLength)
  const views=doc.bufferViews.slice(3)
  for(const view of views){
    const q=view.extensions.EXT_meshopt_compression
    if(view.buffer!==1||q.buffer!==0||q.count*q.byteStride!==view.byteLength)throw Error("unexpected source format")
    const offset=view.byteOffset||0
    MeshoptDecoder.decodeGltfBuffer(out.subarray(offset,offset+view.byteLength),q.count,q.byteStride,bin.subarray(q.byteOffset,q.byteOffset+q.byteLength),q.mode,q.filter||'NONE')
    delete view.extensions
    view.buffer=0
  }
  for(const a of doc.accessors){
    if(a.bufferView<3||a.sparse)throw Error('unexpected accessor')
    a.bufferView-=3
  }
  for(const m of doc.materials){delete m.normalTexture;delete m.occlusionTexture}
  delete doc.images;delete doc.textures;delete doc.samplers
  for(const key of ['extensionsRequired','extensionsUsed'])doc[key]=doc[key].filter(t=>!['EXT_meshopt_compression','KHR_texture_basisu'].includes(t))
  doc.buffers=[{byteLength:out.length}]
  doc.bufferViews=views
  const json=Buffer.from(JSON.stringify(doc)),padded=Buffer.alloc((json.length+3)&~3,32)
  json.copy(padded)
  const words=(...a)=>Buffer.from(new Uint32Array(a).buffer)
  fs.writeFileSync(destination,Buffer.concat([words(0x46546c67,2,28+padded.length+out.length,padded.length,0x4e4f534a),padded,words(out.length,0x004e4942),out]))
}
decode(process.argv[2],process.argv[3]).catch(e=>{console.error(e);process.exitCode=1})
