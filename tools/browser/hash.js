// Read at most two 4 MiB blocks concurrently. Bound both working memory and
// in-flight digests, retain the original chunk layout and manifest order.
async function airMediaHashes(blob,onChunk){
  const hashes=[];
  const lanes=(navigator.deviceMemory||4)>=4&&(navigator.hardwareConcurrency||2)>1?2:1;
  for(let start=0;start<blob.size;start+=lanes*backupChunk){
    const batch=[];
    for(let i=start;i<Math.min(start+lanes*backupChunk,blob.size);i+=backupChunk){
      const part=blob.slice(i,i+backupChunk);
      batch.push(part.arrayBuffer().then(hashBlock).then(bytes=>[hex(bytes),part.size]));
    }
    for(const [hash,size] of await Promise.all(batch)){
      hashes.push(hash);onChunk(size);
    }
  }
  return hashes;
}
