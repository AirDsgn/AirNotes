// Bitwise float regression for colour functions extracted from the supplied HTML.
'use strict';
const fs=require('node:fs'),gz=require('node:zlib'),path=require('node:path');
const root=path.resolve(__dirname,'..');
const app=fs.readFileSync(path.join(root,'original/AirNotes.html'),'utf8');
const code=gz.gunzipSync(fs.readFileSync(path.join(root,'build/runtime/web/grade.js.gz'))).toString();
let orig=app.slice(app.indexOf('const fxControls = {'),app.indexOf('function gradeCubeBlob('));
const load=body=>Function(body+'\nreturn gradeGrid;')();
let old=load(orig),test=load(code.slice(0,code.indexOf('self.onmessage')));
let seed=120216;
function rand(){seed=(Math.imul(1664525,seed)+1013904223)>>>0;return seed/2**32;}
const u=()=>rand()*200-100,h=()=>'#'+Math.floor(rand()*2**24).toString(16).padStart(6,'0'),curve=()=>[1,2,3].map(()=>rand()*.48-.24);
const lut=Buffer.from(Array.from({length:17**3*3},()=>Math.round(rand()*255))).toString('base64');
const mid={ev:.4,temp:14,tint:7,contrast:18,sat:115,midWheel:'#92aa80',shadows:23,highlights:-10,blue:[0,.1,0],hue:162,selective:37};
let recipes=[{},{ev:.3},{ev:1,sat:156,temp:-81,contrast:35},{shadows:28,highlights:-10},mid,{...mid,lut,lutMix:70},{blacks:-100,whites:100,hue:360,selective:-100,lowWheel:'#fff000'}];
for(let i=0;i<120;i++)recipes.push({ev:u()*.03,temp:u(),tint:u(),contrast:u(),sat:100+u(),...(rand()<.4?{lut,lutMix:rand()*100}:{}),...(rand()<.5?{selective:u(),hue:rand()*360}:{}),...(rand()<.5?{lowWheel:h(),highWheel:h()}:{}),...(rand()<.5?{rgb:curve(),red:curve(),blue:curve(),green:curve()}:{}),...(rand()<.5?{blacks:u(),whites:u(),shadows:u(),highlights:u()}:{})});
for(const f of recipes)for(const n of [17,33]){
 let a=old(f,n),b=test(f,n);
 if(!Buffer.from(a.buffer).equals(Buffer.from(b.buffer))){const j=a.findIndex((num,i)=>!Object.is(num,b[i]));console.log('diff',j,a[j],b[j],Object.keys(f));process.exit(1)}
}
console.log('Match',recipes.length*2);
if(process.argv.includes("--times"))for(const f of recipes.slice(0,7)){
 let values=[];
 for(const fn of [old,test]){
    let times=[];
    for(let i=0;i<25;i++){
      const t=performance.now();fn(f,33);times.push(performance.now()-t);
    }
    values.push(times.sort((a,b)=>a-b)[12].toFixed(3))
 }
 console.log(Object.keys(f).length,values)
}
