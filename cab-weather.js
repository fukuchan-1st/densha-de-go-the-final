import {WEATHER,weatherType} from './weather.js?v=178';

const SWEEP_SECONDS=1.4, MAX_PARTICLES=560;
const QUARTER_TURN_TRAINS=new Set(['e233','e233-3000','e235','e353','e257-5000','719-5000']);

export function wiperMotion(trainId){
 return QUARTER_TURN_TRAINS.has(trainId)?'quarter-turn':'side-to-side';
}

export function findWindshield(pixels,width,height,origin){
 const open=new Uint8Array(width*height);
 const ceiling=Math.ceil(height*.70);
 for(let y=0;y<ceiling;y++)for(let x=0;x<width;x++){
  const i=y*width+x;
  if(pixels[i*4+3]<=62)open[i]=1;
 }
 let result=null,closest=Infinity;
 for(let seed=0;seed<open.length;seed++){
  if(!open[seed])continue;
  const queue=[seed];
  open[seed]=0;
  let left=width,top=height,right=0,bottom=0,distance=Infinity;
  for(let head=0;head<queue.length;head++){
   const i=queue[head],x=i%width,y=Math.floor(i/width);
   left=Math.min(left,x);top=Math.min(top,y);right=Math.max(right,x);bottom=Math.max(bottom,y);
   distance=Math.min(distance,(x-origin.x)**2+(y-origin.y)**2);
   for(const next of [x>0?i-1:-1,x<width-1?i+1:-1,i-width,i+width]){
    if(!open[next])continue;
    open[next]=0;queue.push(next);
   }
  }
  if(queue.length>=width*height*.025&&distance<closest){
   closest=distance;result={left,top,right:right+1,bottom:bottom+1};
  }
 }
 return result;
}

export function wiperAngle(phase,range,motion){
 const oscillation=Math.cos(2*Math.PI*phase);
 return motion==='quarter-turn'?(1-oscillation)*Math.PI/4:-range*oscillation;
}

export function bladePosition({pivot,armLength},angle){
 return {x:pivot.x+armLength*Math.sin(angle),y:pivot.y-armLength*Math.cos(angle)};
}

export function wipedBySweep(drop,geometry,previous,current){
 const {pivot,armLength,bladeHalf,motion}=geometry;
 const margin=drop.size+3;
 if(motion==='quarter-turn'){
  const left=pivot.x-drop.x,up=pivot.y-drop.y;
  const radius=Math.hypot(left,up);
  if(radius<armLength*.36-margin||radius>armLength+margin)return false;
  const angle=Math.atan2(up,left),fringe=margin/radius;
  return angle>=Math.min(previous,current)-fringe&&angle<=Math.max(previous,current)+fringe;
 }
 const from=bladePosition(geometry,previous).x,to=bladePosition(geometry,current).x;
 const x=Math.max(Math.min(from,to),Math.min(Math.max(from,to),drop.x));
 const y=pivot.y-Math.sqrt(Math.max(0,armLength**2-(x-pivot.x)**2));
 return Math.abs(drop.x-x)<=margin&&Math.abs(drop.y-y)<=bladeHalf+margin;
}

export class CabWeather{
 constructor(trainId){
  this.motion=wiperMotion(trainId);
  this.particles=[];this.phase=0;this.carry=0;this.bounds=undefined;
 }
 measure(ctx,origin){
  const probe=document.createElement('canvas');
  probe.width=160;probe.height=90;
  const reduced=probe.getContext('2d',{willReadFrequently:true});
  const {width,height}=ctx.canvas,sx=width/probe.width,sy=height/probe.height;
  reduced.drawImage(ctx.canvas,0,0,probe.width,probe.height);
  const rgba=reduced.getImageData(0,0,probe.width,probe.height).data;
  const glass=findWindshield(rgba,probe.width,probe.height,{x:(origin?.x??width/2)/sx,y:(origin?.y??height*.3)/sy});
  if(!glass)return null;
  const left=glass.left*sx,top=glass.top*sy,right=glass.right*sx,bottom=glass.bottom*sy;
  const span=right-left,rise=bottom-top;
  if(this.motion==='quarter-turn'){
   const pivot={x:right-span*.05,y:bottom-Math.min(10,rise*.04)};
   return {left,top,right,bottom,pivot,motion:this.motion,armLength:Math.min(span*.42,rise*.9)};
  }
  const pivot={x:left+span*.5,y:bottom+Math.min(24,rise*.06)};
  const reach=span*.41, edgeHeight=rise*.31;
  return {left,top,right,bottom,pivot,armLength:Math.hypot(reach,edgeHeight),
   range:Math.atan2(reach,edgeHeight),bladeHalf:rise*.28};
 }
 render(ctx,origin,state,dt,inTunnel){
  const weather=weatherType(state.weather),kind=inTunnel?null:WEATHER[weather].precipitation;
  if(!kind&&!this.particles.length&&!state.wiper&&!this.phase)return;
  if(this.bounds===undefined)this.bounds=this.measure(ctx,origin);
  if(!this.bounds)return;
  const {left,right,top,bottom,range}=this.bounds;
  if(kind){
   const intensity=weather==='heavySnow'?2.7:weather==='thunderstorm'||weather==='typhoon'?2:1;
   this.carry+=dt*intensity*((kind==='rain'?39:26)+Math.min(28,(state.v??0)*.8));
   const count=Math.min(Math.floor(this.carry),MAX_PARTICLES-this.particles.length);
   this.carry%=1;
   for(let i=0;i<count;i++){
    const snow=kind==='snow',size=(snow?1.7:1.1)+Math.random()*(snow?3.3:2.8);
    this.particles.push({x:left+Math.random()*(right-left),y:top+Math.random()*(bottom-top),
     snow,size,age:0,life:snow?3+Math.random()*8:2+Math.random()*7,drift:Math.random()-.5});
   }
  }
  const previous=wiperAngle(this.phase,range,this.motion);
  const wiping=Boolean(state.wiper||this.phase);
  if(wiping&&dt>0){
   const next=this.phase+dt/SWEEP_SECONDS;
   this.phase=next>=1&&!state.wiper?0:next%1;
  }
  const angle=wiperAngle(this.phase,range,this.motion);
  this.particles=this.particles.filter(drop=>{
   drop.age+=dt;
   drop.x+=drop.drift*dt*(drop.snow?5:12);
   drop.y+=dt*(drop.snow?2.5:6+drop.size*4)*Math.min(1,drop.age*2);
   return drop.age<drop.life&&drop.y<bottom+drop.size&&
    !(wiping&&dt>0&&wipedBySweep(drop,this.bounds,previous,angle));
  });
  // The cab artwork already occupies the opaque pixels of this canvas.
  ctx.save();
  ctx.globalCompositeOperation='destination-over';
  if(wiping)this.drawWiper(ctx,this.bounds,angle);
  for(const drop of this.particles)this.drawDrop(ctx,drop);
  ctx.restore();
 }
 drawWiper(ctx,geometry,angle){
  const {pivot,bladeHalf,motion,armLength}=geometry;
  ctx.save();ctx.lineCap='round';
  const stroke=(x1,y1,x2,y2,width,color)=>{
   ctx.lineWidth=width;ctx.strokeStyle=color;ctx.beginPath();ctx.moveTo(x1,y1);ctx.lineTo(x2,y2);ctx.stroke();
  };
  if(motion==='quarter-turn'){
   const dx=-armLength*Math.cos(angle),dy=-armLength*Math.sin(angle);
   stroke(pivot.x,pivot.y,pivot.x+dx*.68,pivot.y+dy*.68,5,'#30383d');
   stroke(pivot.x+dx*.36,pivot.y+dy*.36,pivot.x+dx,pivot.y+dy,7,'#151b1e');
   stroke(pivot.x+dx*.38,pivot.y+dy*.38,pivot.x+dx*.98,pivot.y+dy*.98,1.2,'#626e74');
   ctx.restore();
   return;
  }
  const {x,y}=bladePosition(geometry,angle);
  stroke(pivot.x-3,pivot.y,x-3,y,5,'#20282c');
  stroke(pivot.x+3,pivot.y,x+3,y,3,'#414a4e');
  stroke(x,y-bladeHalf,x,y+bladeHalf,6,'#151b1e');
  stroke(x+1,y-bladeHalf,x+1,y+bladeHalf,1.2,'#626e74');
  ctx.restore();
 }
 drawDrop(ctx,drop){
  const {x,y,size,snow,age,life}=drop;
  ctx.globalAlpha=Math.min(1,age*13,life-age)*.9;
  ctx.beginPath();
  if(snow){
   ctx.fillStyle='#f5fcff';
   ctx.ellipse(x,y,size,size*.74,drop.drift,0,Math.PI*2);ctx.fill();
   return;
  }
  ctx.ellipse(x,y,size,size*(1.2+Math.min(1,age)),drop.drift*.16,0,Math.PI*2);
  ctx.lineWidth=1.2;ctx.strokeStyle='#284353b8';ctx.stroke();
  ctx.fillStyle='#699aaa70';ctx.fill();
  ctx.beginPath();ctx.ellipse(x-size*.32,y-size*.5,size*.29,size*.52,drop.drift*.16,0,Math.PI*2);
  ctx.fillStyle='#e7f9ffdc';ctx.fill();
 }
}
