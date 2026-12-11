import {interpolateKnots} from './track-layout.js?v=179';

// 名鉄の支線(犬山線・各務原線など)。線形は OpenStreetMap、高低は国土地理院 DEM から
// tools/import-meitetsu-branches.py が作る。線路は OSM の「この向きの線」(D) を中心線に持つ。
// 各駅の station.diagram は「路線データの向き(最初の駅→最後の駅)の運転士から見て左→右」の並び:
//  D この向きの本線、U 反対向きの本線、d/u その横の副本線、s その他の線、P ホーム(P:8 で幅 8 m)。
// 逆向き(新鵜沼→名鉄名古屋など)は並びを左右反転し、U を自列車の線にする。
// ホームの縁は線路中心から 1.55 m。ドア側は自列車の線に接するホームの側から決めるので必ず一致する。
const CLEAR=1.55,SPACING=3.8,ISLAND=6,SIDE=3.5,RAMP=110,LOOP=70;
const ease=x=>{const t=Math.max(0,Math.min(1,x));return t*t*(3-2*t);};

export function isMeitetsuBranch(route){return !!route?.meitetsuBranch;}

export function parseMeitetsuDiagram(text){
 return (text||'P D U P').trim().split(/\s+/).map(token=>token[0]==='P'?{kind:'P',width:Number(token.split(':')[1])||null}:{kind:'T',role:token});
}

// 並びから各線路の横位置(D=0 基準、右向き正)とホームの範囲を作る。
export function stationSection(text,reverse=false){
 let tokens=parseMeitetsuDiagram(text);
 if(reverse)tokens=[...tokens].reverse();
 const tracks=[];
 tokens.forEach((token,i)=>{
  if(token.kind!=='T')return;
  const last=tracks.at(-1);
  // 直前の線路との間にホームがあれば島式(ホーム幅+両側 1.55 m)、無ければ線路間隔 3.8 m。
  const between=last?tokens.slice(last.index+1,i).find(t=>t.kind==='P'):null;
  const x=!last?0:last.x+(between?2*CLEAR+(between.width??ISLAND):SPACING);
  tracks.push({role:token.role,x,index:i});
 });
 const anchor=(tracks.find(t=>t.role==='D')??tracks[0]).x;
 for(const t of tracks)t.x-=anchor;
 const spans=tokens.map((token,i)=>{
  if(token.kind!=='P')return null;
  const left=tracks.findLast(t=>t.index<i),right=tracks.find(t=>t.index>i);
  if(left&&right)return [left.x+CLEAR,right.x-CLEAR];
  if(left)return [left.x+CLEAR,left.x+CLEAR+(token.width??SIDE)];
  if(right)return [right.x-CLEAR-(token.width??SIDE),right.x-CLEAR];
  return null;
 }).filter(Boolean);
 return {tracks,platforms:spans};
}

function sectionsOf(route){
 const reverse=!!route.reverseDirection,sign=reverse?-1:1,length=route.length??route.stations.at(-1).s;
 const platformM=Math.min(220,Math.max(90,(route.carCount??6)*(route.carLengthM??19)+30,route.platformLengthM??0));
 const all=(route.sceneryStations??route.stations).filter(st=>!st.displayOnly);
 return {reverse,sign,length,platformM,stations:all.map(st=>{
  // 自列車の線(D または U)が x=0 にくるよう、この向きの並びを使う。並びは路線データの向きで書かれている。
  const section=stationSection(st.diagram,reverse);
  return {st,section,p0:st.s-platformM+18,p1:st.s+18};
 })};
}

function doubleAt(route,s){
 const rows=route.trafficSections??[];
 const row=rows.find(x=>s>=x.sStart&&s<=x.sEnd);
 return (row?.tracks??2)>=2;
}

// 反対向き本線(U)の横位置。駅の前後 RAMP m で駅の位置へ寄せる。単線区間は駅の中だけ。
function otherMain(route,info){
 const {sign,stations}=info;
 return s=>{
  let best=null,weight=0;
  for(const item of stations){
   const u=item.section.tracks.find(t=>t.role==='U');
   if(!u)continue;
   const w=Math.min(ease((s-item.p0+RAMP)/RAMP),ease((item.p1+RAMP-s)/RAMP));
   if(w>weight){weight=w;best=u.x;}
  }
  // 逆向きの路線では、自列車の線が U(x≠0)、反対向きの線が D(x=0)。
  const base=doubleAt(route,s)?sign*SPACING:null;
  if(best==null)return base;
  if(base==null)return weight>0?best*weight:null;
  return base+(best-base)*weight;
 };
}

export function prepareMeitetsuBranch(source){
 const info=sectionsOf(source),{reverse,length,platformM,stations}=info;
 const key=[length.toFixed(1),reverse,stations[0]?.st.name,stations.at(-1)?.st.name,stations.length,platformM].join(':');
 if(source.meitetsuLayoutKey===key)return source;
 const other=otherMain(source,info);
 // 逆向きでは自列車が U を走る。U の位置は otherMain の値(D 基準)。
 const samples=[];for(let s=-300;s<length+300;s+=10)samples.push(s);samples.push(length+300);
 const uKnots=samples.map(s=>[s,other(s)]);
 const runs=[];let run=null;
 for(const [s,x] of uKnots){if(x==null){run=null;continue;}if(!run){run=[];runs.push(run);}run.push([s,x]);}
 const neighborTracks=[];
 let drivingTrack;
 // 単線区間(飯田線など)では反対向きの線は行き違い駅の中だけにあり、passingLoop の印を付ける。
 const loop=r=>r.every(([s])=>!doubleAt(source,s))?{passingLoop:true}:{};
 if(reverse){
  drivingTrack=uKnots.map(([s,x])=>[s,x??0]);
  const allDouble=samples.every(s=>doubleAt(source,s));
  if(allDouble)neighborTracks.push({key:'D',knots:[[-300,0],[length+300,0]],direction:'opposing',mainCorridor:true,trafficMain:true});
  else for(const r of runs)if(r.length>1)neighborTracks.push({key:'D',knots:r.map(([s])=>[s,0]),direction:'opposing',mainCorridor:true,trafficMain:true,...loop(r)});
 }else{
  drivingTrack=[[-300,0],[length+300,0]];
  for(const r of runs)if(r.length>1)neighborTracks.push({key:'U',knots:r,direction:'opposing',mainCorridor:true,trafficMain:true,...loop(r)});
 }
 const stationLayouts={...source.stationLayouts},doors=new Map(),audit=[];
 for(const {st,section,p0,p1} of stations){
  const own=section.tracks.find(t=>t.role===(reverse?'U':'D'))??section.tracks[0];
  // 側線・副本線: 駅の前後で最寄りの本線へつなぐ。
  for(const t of section.tracks){
   if(['D','U'].includes(t.role))continue;
   const mains=section.tracks.filter(m=>['D','U'].includes(m.role));
   const join=mains.sort((a,b)=>Math.abs(a.x-t.x)-Math.abs(b.x-t.x))[0]?.x??0;
   const lead=t.role==='s'?40:LOOP;
   neighborTracks.push({key:'station-'+t.role,station:st.name,direction:'scenery',
    knots:[[p0-40-lead,join],[p0-40,t.x],[p1+40,t.x],[p1+40+lead,join]].filter(([s])=>s>-300&&s<length+300)});
  }
  const rel=[p0-st.s,p1-st.s];
  const platforms=section.platforms.map(([lo,hi])=>({edges:[[rel[0],lo,hi],[rel[1],lo,hi]],roof:[rel[1]-platformM*.6-4,rel[1]-6],boarding:false,meitetsuDiagram:true}));
  const ownX=own.x;
  const touching=platforms.filter(p=>Math.abs(p.edges[0][1]-(ownX+CLEAR))<.05||Math.abs(p.edges[0][2]-(ownX-CLEAR))<.05);
  const sideOf=p=>(p.edges[0][1]+p.edges[0][2])/2<ownX?'left':'right';
  touching.sort((a,b)=>(sideOf(a)===(st.doorSide??'left')?0:1)-(sideOf(b)===(st.doorSide??'left')?0:1));
  let board=touching[0];
  if(!board){
   // 資料の並びで自列車の線にホームが無い場合(通過線)は、左側に単式ホームを置く。
   board={edges:[[rel[0],ownX-CLEAR-SIDE,ownX-CLEAR],[rel[1],ownX-CLEAR-SIDE,ownX-CLEAR]],roof:[rel[1]-platformM*.6-4,rel[1]-6],boarding:false,meitetsuDiagram:true,fallback:true};
   platforms.push(board);
  }
  board.boarding=true;doors.set(st.name,sideOf(board));
  stationLayouts[st.name]={platforms,layoutSource:st.layoutSource,diagramSection:st.diagram,stopTrack:own.role,meitetsuDiagram:true};
  audit.push({name:st.name,diagram:st.diagram,tracks:section.tracks.map(t=>t.role+':'+Math.round(t.x*10)/10).join(' '),door:doors.get(st.name)});
 }
 const door=st=>doors.has(st.name)?{...st,doorSide:doors.get(st.name)}:st;
 return {...source,leftTrafficVersion:5,trafficSide:'left',meitetsuLayoutKey:key,drivingTrack,neighborTracks,stationLayouts,
  stations:source.stations.map(door),sceneryStations:(source.sceneryStations??source.stations).map(door),meitetsuStationAudit:audit,corridorSceneryPrepared:true};
}

// 2000年より前に登場した車両(1200系 1991年、3100系 1993年)は犬山橋の道路併用時代を走る。
export const MEITETSU_DEBUT_YEAR={mei1200:1991,mei3120:1993,mei2000:2004,mei3300:2004};
export function applyMeitetsuEra(route,vehicle){
 if(!isMeitetsuBranch(route))return route;
 const year=MEITETSU_DEBUT_YEAR[vehicle]??2026;
 const street=(route.structures??[]).filter(x=>x.kind==='street'&&year<(x.until??2000));
 const structures=(route.structures??[]).filter(x=>x.kind!=='street'||street.includes(x));
 if(!street.length)return {...route,structures,meitetsuEra:'current'};
 const cut=rows=>{
  const out=[];
  for(const row of rows??[]){
   let parts=[row];
   for(const z of street)parts=parts.flatMap(p=>p.sEnd<=z.sStart||p.sStart>=z.sEnd?[p]:[p.sStart<z.sStart?{...p,sEnd:z.sStart}:null,p.sEnd>z.sEnd?{...p,sStart:z.sEnd}:null].filter(Boolean));
   out.push(...parts);
  }
  out.push(...street.map(z=>({sStart:z.sStart,sEnd:z.sEnd,kmh:Math.min(z.kmh??25,...(rows??[]).filter(r=>r.sStart<z.sEnd&&r.sEnd>z.sStart).map(r=>r.kmh))})));
  return out.sort((a,b)=>a.sStart-b.sStart);
 };
 return {...route,structures,limits:cut(route.limits),limitsByVehicle:undefined,meitetsuEra:'street-1999'};
}

// ---- 描画: 併用軌道(道路の中央を複線で走る)、トラス橋、川面。
export function addMeitetsuScenery(world,T,group,start,end,tracks){
 if(!isMeitetsuBranch(world.route))return;
 const structures=(world.route.structures??[]).filter(x=>x.sStart<end&&x.sEnd>start);
 const envelope=s=>{const xs=tracks.filter(r=>s>=r.start&&s<=r.end).map(r=>r.offset(s));return xs.length?[Math.min(...xs),Math.max(...xs)]:[0,0];};
 for(const item of structures){
  const a=Math.max(start,item.sStart),b=Math.min(end,item.sEnd);
  if(b<=a)continue;
  if(item.kind==='street'){
   const center=s=>{const [l,r]=envelope(s);return (l+r)/2;},half=s=>{const [l,r]=envelope(s);return (r-l)/2;};
   const level=s=>world.deckHeight(s)+.17;
   world.ribbon(group,a,b,center,s=>2*half(s)+2*(CLEAR+3.4),level,'#5d6163',2);
   // 車線の区画線(線路の外側)と路側線。
   for(const side of[-1,1]){
    world.ribbon(group,a,b,s=>center(s)+side*(half(s)+1.45),.12,s=>level(s)+.006,'#e6e2cf',2);
    world.ribbon(group,a,b,s=>center(s)+side*(half(s)+CLEAR+3.25),.15,s=>level(s)+.006,'#e6e2cf',2);
   }
  }
  if(item.kind==='bridge'&&item.water){
   world.ribbon(group,a,b,s=>{const [l,r]=envelope(s);return (l+r)/2;},420,s=>-.12,'#536f78',8);
  }
  if(item.kind==='bridge'&&item.truss)addTruss(world,T,group,item,a,b,envelope);
 }
}

function addTruss(world,T,group,item,a,b,envelope){
 const material=world.mat('#6f7f7c'),panel=10.5,height=5.6;
 const beam=(p,q,size)=>{const m=new T.Mesh(world.box,material),d=q.clone().sub(p);m.position.copy(p).add(q).multiplyScalar(.5);m.lookAt(q);m.scale.set(size,size,d.length());m.userData.shadowCaster=true;group.add(m);};
 const point=(s,side)=>{const [l,r]=envelope(s),x=side<0?l-2.6:r+2.6,f=world.frame(s,x),p=f.p.clone();p.y+=world.deckHeight(s);return p;};
 const first=Math.ceil((a-item.sStart)/panel)*panel+item.sStart;
 for(const side of[-1,1]){
  for(let s=first;s+panel<=Math.min(b,item.sEnd)+.01;s+=panel){
   const p=point(s,side),q=point(s+panel,side),top=v=>v.clone().add(new T.Vector3(0,height,0));
   const index=Math.round((s-item.sStart)/panel);
   beam(p,q,.45);beam(top(p),top(q),.5);
   beam(index%2?top(p):p,index%2?q:top(q),.32);
   beam(p,top(p),.22);
  }
 }
}

// 併用区間を走る自動車。線路の外側の車線を、左側通行で上下に流す。
export class MeitetsuStreetTraffic{
 constructor(world,T){
  this.world=world;this.T=T;this.cars=[];
  this.zones=(world.route.structures??[]).filter(x=>x.kind==='street');
 }
 build(){
  const {world,T}=this,box=world.box,colors=['#d9d9d2','#2f4d66','#9e3b31','#8c918f','#c9b98f','#1f2326'];
  let n=0;
  for(const zone of this.zones)for(const dir of[1,-1])for(let k=0;k<3;k++){
   const car=new T.Group(),color=colors[n++%colors.length];
   const part=(w,h,d,y,z,c)=>{const m=new T.Mesh(box,world.mat(c));m.scale.set(w,h,d);m.position.set(0,y,z);m.userData.shadowCaster=true;car.add(m);};
   part(1.7,.62,4.2,.62,0,color);part(1.5,.6,2.2,1.2,-.15,color);part(1.52,.4,1.8,1.25,-.15,'#26343c');
   world.scene.add(car);
   const length=zone.sEnd-zone.sStart+120;
   this.cars.push({car,zone,dir,distance:(k/3+(dir>0?0:.17))*length,length,speed:(dir>0?7.5:8.3)+k*.6});
  }
 }
 update(s,dt){
  if(!this.zones.length)return;
  if(!this.cars.length)this.build();
  const world=this.world;
  for(const c of this.cars){
   c.distance=(c.distance+c.speed*dt)%c.length;
   const along=c.dir>0?c.zone.sStart-60+c.distance:c.zone.sEnd+60-c.distance;
   const lanes=[world.driveOffset(along),...(world.route.neighborTracks??[]).filter(t=>t.trafficMain&&t.knots[0][0]<=along&&t.knots.at(-1)[0]>=along).map(t=>interpolateKnots(t.knots,along))];
   const lo=Math.min(...lanes),hi=Math.max(...lanes);
   // 左側通行: 路線の向きに進む車は左の車線、逆向きは右の車線。
   const x=c.dir>0?lo-CLEAR-1.7:hi+CLEAR+1.7;
   const f=world.frame(along,x);
   c.car.position.copy(f.p);c.car.position.y+=world.deckHeight(along)+.17;
   c.car.rotation.set(0,f.angle+(c.dir>0?0:Math.PI),0);
   c.car.visible=Math.abs(along-s)<1500;
  }
 }
}

// Buildings and trees stay off the river beside a water bridge (Kiso, Kiso-gawa crossings).
export function meitetsuOverWater(route,s,margin=25){
 if(!route?.meitetsuBranch)return false;
 return (route.structures??[]).some(x=>x.water&&s>=x.sStart-margin&&s<=x.sEnd+margin);
}
