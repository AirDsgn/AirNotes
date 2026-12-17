// FFmpeg often requests 32 KiB at a time from WORKERFS. Avoid a synchronous
// FileReader round-trip for each packet. Keep a maximum of two 512 KiB
// windows shared by every input on this mount, never cache across commands.
function airBufferReads(root){
  if(!root?.contents||typeof FileReaderSync!=='function')return;
  const reader=new FileReaderSync(),cache=[],window=512*1024;
  for(const node of Object.values(root.contents)){
    const base=node.stream_ops,blob=node.contents;
    if(!base?.read||!(blob instanceof Blob))continue;
    node.stream_ops={...base,read(stream,buffer,offset,length,position){
      if(position>=blob.size||length===0)return 0;
      if(position<0||length<0||length>window||!Number.isSafeInteger(position))
        return base.read(stream,buffer,offset,length,position);
      const count=Math.min(blob.size-position,length);
      const hit=cache.findIndex(b=>b.file===blob&&position>=b.start&&position+count<=b.end);
      let block;
      if(hit>=0)block=cache.splice(hit,1)[0];
      else{
        const sequential=cache.some(b=>b.file===blob&&position>=b.start&&position<=b.end);
        const size=blob.size<=window||sequential?window:Math.max(128*1024,count);
        const start=Math.max(0,Math.min(position,blob.size-size)),end=Math.min(blob.size,start+size);
        const bytes=new Uint8Array(reader.readAsArrayBuffer(blob.slice(start,end)));
        if(bytes.length!==end-start)throw Error('Не удалось прочитать медиафайл целиком.');
        block={file:blob,start,end,bytes};
        if(cache.length===2)cache.pop();
      }
      cache.unshift(block);
      const src=position-block.start;
      buffer.set(block.bytes.subarray(src,src+count),offset);
      return count;
    }};
  }
}
