    // A short clip's sampling regions overlap. Read it just once. Large
    // clips still use the exact same sparse sample offsets as the original.
    const small=size<=step*16?new Uint8Array(await src.blob.arrayBuffer()):null;
    const lanes=Math.min(4,navigator.hardwareConcurrency||2);
    for(let start=0;start<groups;start+=lanes){
      signal.throwIfAborted();
      const batch=[];
      for(let i=start;i<Math.min(start+lanes,groups);i++){
        const offset=Math.floor(Math.max(0,size-step)*i/Math.max(1,groups-1));
        const chunk=small?Promise.resolve(small.subarray(offset,offset+step)):
          src.blob.slice(offset,offset+step).arrayBuffer();
        batch.push(chunk.then(hashBlock).then(hex));
      }
      hashes.push(...await Promise.all(batch));
    }
    signal.throwIfAborted();
