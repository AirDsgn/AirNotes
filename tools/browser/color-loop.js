  // For a straight curve the original five knots are exact binary quarters.
  // Interpolation through these knots is exactly clamp(x,0,1). Keep the
  // original sequence of operations whenever any handle has moved.
  for(let i=0;i<neutral.length;i++){
    if(neutral[i].every((v,j)=>v===j/4))neutral[i]=null;
  }
  const master=neutral[0],red=neutral[1],green=neutral[2],blue=neutral[3];
  const common=(x,channel)=>{
    if(!master&&!channel)return fxUnit(x);
    const tone=master?curve(x,master):fxUnit(x);
    return channel?curve(tone,channel):fxUnit(tone);
  };
  const wheelsOn=wheels.some(w=>w.some(x=>x!==0));
  const split=!!(shadows||highlights||blacks||whites||wheelsOn);
  let index=0;
  for(let b=0;b<size;b++)for(let g=0;g<size;g++)for(let r=0;r<size;r++){
    const R=colors[0][r],G=colors[1][g],B=colors[2][b];
    const y=fxUnit(R*.2126+G*.7152+B*.0722);
    let shadow=0,light=0,offset=0,mult=1;
    if(split){
      shadow=(1-y)**3;light=y**3;
      offset=.003*(shadows*shadow*4*y+highlights*light*4*(1-y))+.002*(blacks*shadow+whites*light);
    }
    if(selective){
      rgb[0]=R;rgb[1]=G;rgb[2]=B;
      const dist=Math.abs(colorHue(rgb)-hue);
      mult=1+Math.max(0,1-Math.min(dist,360-dist)/50)*selective/100;
    }
    let rr=(y+(R-y)*sat*mult-.5)*contrast+.5+offset;
    let gg=(y+(G-y)*sat*mult-.5)*contrast+.5+offset;
    let bb=(y+(B-y)*sat*mult-.5)*contrast+.5+offset;
    if(wheelsOn){
      const mid=4*y*(1-y);
      rr=rr+wheels[0][0]*shadow+wheels[1][0]*mid+wheels[2][0]*light;
      gg=gg+wheels[0][1]*shadow+wheels[1][1]*mid+wheels[2][1]*light;
      bb=bb+wheels[0][2]*shadow+wheels[1][2]*mid+wheels[2][2]*light;
    }
    rr=common(rr,red);gg=common(gg,green);bb=common(bb,blue);
    if(lut){
      sampleColorGrid(lut,17,rr,gg,bb,mapped);
      rr+=(mapped[0]/255-rr)*mix/100;
      gg+=(mapped[1]/255-gg)*mix/100;
      bb+=(mapped[2]/255-bb)*mix/100;
    }
    grid[index++]=rr;grid[index++]=gg;grid[index++]=bb;
  }
