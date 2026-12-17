// Run inside a browser Worker after tools/browser/read.js.
self.onmessage=()=>{
  try{
    let reads=0,checked=0;
    const nodes=[17,131072,524287,524288,524289,1328719,4600001].map((size,idx)=>{
      const bytes=new Uint8Array(size);
      for(let i=0;i<size;i++)bytes[i]=(i*73+(i>>11)*91+idx*43)&255;
      const contents=new Blob([bytes]);
      return {bytes,contents,stream_ops:{read(stream,buf,off,n,pos){
        const slice=bytes.subarray(pos,pos+n);buf.set(slice,off);return slice.length;
      }}};
    });
    airBufferReads({contents:nodes});
    function test(node,start,n){
      const out=new Uint8Array(n+17);out.fill(128);
      const actual=node.stream_ops.read({node},out,9,n,start);
      if(actual!==Math.max(0,Math.min(node.bytes.length-start,n)))throw Error('read length '+[start,n]);
      for(let i=0;i<actual;i++)if(out[i+9]!==node.bytes[i+start])throw Error('read mismatch '+[start,n,i]);
      if(out[8]!==128||out[9+actual]!==128)throw Error('overrun');
      reads++;checked+=actual;
    }
    for(const node of nodes){
      for(let i=0;i<node.bytes.length;i+=32768)test(node,i,32768);
      for(const pos of [0,1,131070,131071,524287,524288,1309513,node.bytes.length-1,node.bytes.length,node.bytes.length+1])
        for(const n of [0,1,47,32768,262113,524288,524289])test(node,pos,n);
    }
    for(let i=0;i<120;i++)test(nodes[i%nodes.length],i*130073%1345203,2+i*839%107001);
    self.postMessage({reads,checked});
  }catch(e){self.postMessage({error:String(e)});}
};
