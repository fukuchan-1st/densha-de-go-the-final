import {interpolateKnots} from './track-layout.js?v=175';

// Platform faces come from the operator's diagrams. Widths and leads are
// estimates in metres, relative to each scenario's running line.
const layouts={
 '新百合ヶ丘':{tracks:[-9,13.2,17.4,26.4],islands:[[-9,0],[4.2,13.2],[17.4,26.4]]},
 '相模大野':{tracks:[-9,13.2],islands:[[-9,0],[4.2,13.2]]},
 '藤沢':{tracks:[-9],islands:[[-9,0],[0,9]],terminal:true},
};
const platform=(start,end,left,right,boarding=false,height=0)=>({
 edges:[[start,left,right],[end,left,right]],roof:[start+18,end-6],boarding,height,keepExtent:true
});
const along=(station,offset,start=-210,end=16)=>{
 const edge=Math.max(12,Math.abs(offset)*4);
 return {knots:[[station+start-edge,offset],[station+end+edge,offset]],direction:'scenery'};
};

export function prepareOdakyu(source){
 if(source.odakyuLayoutPrepared)return source.reverseDirection?prepareOdakyuReturn(source):applyDoorSides(source);
 const reverse=!!source.reverseDirection,sign=reverse?-1:1;
 const stations=source.sceneryStations??source.stations;
 const tracks=(source.neighborTracks??[]).map(t=>({
  ...t,direction:!t.key||t.key==='1'||t.key==='3'?'opposing':'scenery'
 }));
 const stationLayouts={...source.stationLayouts};
 const opposite=s=>tracks.find(t=>!t.key&&t.knots[0][0]<=s&&s<=t.knots.at(-1)[0]);
 for(const station of stations){
  const {name,s}=station,provided=stationLayouts[name],plan=layouts[name];
  if(name==='下北沢'&&provided?.platforms?.length){
   const base=provided.platforms[0];
   const express=source.id!=='odakyu',height=express?11.8:-11.8;
   const left=interpolateKnots(base.edges,0,1),right=interpolateKnots(base.edges,0,2);
   const otherFace=reverse?left-1.55:right+1.55;
   for(const x of [0,otherFace]){
    const track=along(s,x,base.edges[0][0],base.edges.at(-1)[0]);
    tracks.push({...track,height});
    if(x!==0&&!tracks.some(t=>t.key&&t.knots[0][0]<=s&&s<=t.knots.at(-1)[0]&&Math.abs(interpolateKnots(t.knots,s)-x)<1))tracks.push({...track,direction:'opposing'});
   }
   stationLayouts[name]={...provided,platforms:[{...base,keepExtent:true},{...base,boarding:false,keepExtent:true,height}]};
   continue;
  }
  if(provided?.platforms?.length){
   stationLayouts[name]={...provided,platforms:provided.platforms.map(p=>({...p,keepExtent:true}))};
   continue;
  }
  const facing=opposite(s),other=facing?interpolateKnots(facing.knots,s):sign*4.2;
  if(plan){
   const start=plan.terminal&&!reverse? -215:-205,end=plan.terminal&&!reverse?7:17;
   if(plan.terminal){
    // The middle track serves two platform faces. Leave a full island
    // between it and each outer track.
    for(const rail of tracks.filter(t=>!t.key&&t.knots[0][0]<=s+end+85&&t.knots.at(-1)[0]>=s+start-85)){
     const [first]=rail.knots[0],last=rail.knots.at(-1)[0];
     const samples=[...new Set([...rail.knots.map(k=>k[0]),s+start-85,s+start,s+end,s+end+85])].filter(x=>x>=first&&x<=last).sort((a,b)=>a-b);
     rail.knots=samples.map(x=>{
      const weight=Math.max(0,Math.min(1,(x-s-start+85)/85,(s+end+85-x)/85));
      const current=interpolateKnots(rail.knots,x);
      return [x,current+(sign*9-current)*weight];
     });
    }
   }
   for(const x of plan.tracks){
    const track=along(s,sign*x,start,end);
    if(!plan.terminal){
     const connectTo=x<0?0:other;
     track.knots=[[track.knots[0][0]-65,connectTo],...track.knots,[track.knots.at(-1)[0]+65,connectTo]];
    }else if(!reverse){
     track.knots[1][0]=s+end+1;
     track.endBuffer=true;
    }
    tracks.push(track);
   }
   stationLayouts[name]={platforms:plan.islands.map(([a,b])=>{
    const [left,right]=[a*sign,b*sign].sort((a,b)=>a-b);
    return platform(start,end,left+1.55,right-1.55,plan.terminal?b===0:a<=0&&b>=0);
   })};
   continue;
  }
  const left=Math.min(0,other),right=Math.max(0,other);
  stationLayouts[name]={platforms:[
   platform(-205,18,left-7,left-1.55,left===0),
   platform(-205,18,right+1.55,right+7,right===0),
  ]};
 }
 return applyDoorSides({...source,drivingTrack:[[-300,0],[source.length+300,0]],neighborTracks:tracks,stationLayouts});
}

function prepareOdakyuReturn(route){
 // Map_L's rail 3 is the return local path through the four-track
 // section. Its measured offsets move the train between the inner
 // approach at Higashi-Kitazawa and the outer viaduct west of the tunnel.
 const end=route.length+300,preferred=route.id==='odakyu'?'3':'1',drivingTrack=[];
 const available=route.neighborTracks.filter(t=>t.direction==='opposing');
 for(let s=-300;;s=Math.min(s+10,end)){
  const rails=available.filter(t=>t.knots[0][0]<=s&&t.knots.at(-1)[0]>=s&&
   Math.abs(t.heightKnots?.length?interpolateKnots(t.heightKnots,s):t.height??0)<.3)
   .map(t=>({key:t.key,x:interpolateKnots(t.knots,s)})).filter(t=>t.x< -2.6);
  const edge=rails.find(t=>t.key===preferred)?.x??Math.min(0,...rails.map(t=>t.x));
  const previous=drivingTrack.at(-1)?.[1]??edge;
  drivingTrack.push([s,Math.max(previous-.7,Math.min(previous+.7,edge))]);
  if(s===end)break;
 }
 const stationLayouts={...route.stationLayouts};
 for(const {name,s} of route.sceneryStations??route.stations){
  const layout=stationLayouts[name];
  if(!layout?.platforms?.length)continue;
  const x=interpolateKnots(drivingTrack,s);
  const chosen=layout.platforms.find(p=>{
   if(Math.abs(p.height??0)>.3)return false;
   const l=interpolateKnots(p.edges,0,1),r=interpolateKnots(p.edges,0,2);
   return (x<=l&&l-x<=2.05)||(x>=r&&x-r<=2.05);
  });
  const platforms=layout.platforms.map(p=>({...p,boarding:p===chosen}));
  if(!chosen)platforms.push(platform(-205,18,x-7,x-1.55,true));
  stationLayouts[name]={...layout,platforms};
 }
 const neighborTracks=route.neighborTracks.map(t=>({...t,direction:'scenery'}));
 neighborTracks.push({knots:[[-300,0],[end,0]],direction:'opposing'});
 return applyDoorSides({...route,drivingTrack,neighborTracks,stationLayouts});
}

function applyDoorSides(route){
 const setSide=stations=>stations?.map(station=>{
  const platform=route.stationLayouts?.[station.name]?.platforms?.find(p=>p.boarding);
  if(!platform)return station;
  const center=(interpolateKnots(platform.edges,0,1)+interpolateKnots(platform.edges,0,2))/2;
  const drive=interpolateKnots(route.drivingTrack,station.s);
  return {...station,doorSide:center<drive?'left':'right'};
 });
 return {...route,leftTrafficVersion:5,trafficSide:'left',odakyuLayoutPrepared:true,
  stations:setSide(route.stations),sceneryStations:setSide(route.sceneryStations)};
}

export function routeChiyodaExpress(route){
 const stations=route.sceneryStations??route.stations;
 const kyodo=stations.find(station=>station.name==='経堂');
 const noborito=stations.find(station=>station.name==='登戸');
 if(!kyodo||!noborito)return route;
 const reverse=!!route.reverseDirection,sign=reverse?-1:1;
 const fromKyodo=s=>sign*(s-kyodo.s),toNoborito=s=>sign*(noborito.s-s);
 const key=reverse?'1':'2';
 const destination=route.neighborTracks.find(t=>t.key===key&&t.knots[0][0]<=kyodo.s&&t.knots.at(-1)[0]>=kyodo.s);
 if(!destination)return route;
 const turnout=reverse?null:route.neighborTracks.find(t=>t.key==='17'&&t.knots[0][0]>=kyodo.s-340&&t.knots.at(-1)[0]<kyodo.s);
 const switchStart=turnout?.knots[0][0]??kyodo.s-sign*310;
 const switchEnd=turnout?.knots.at(-1)[0]??kyodo.s-sign*245;
 const step=x=>{const u=Math.max(0,Math.min(1,x));return u*u*(3-2*u);};
 const knots=[...new Set([...route.drivingTrack.map(k=>k[0]),...destination.knots.map(k=>k[0]),
  ...(turnout?.knots??[]).map(k=>k[0]),switchStart,switchEnd,kyodo.s,noborito.s, ...stations.map(x=>x.s)])].sort((a,b)=>a-b);
 const drivingTrack=knots.map(s=>{
  const local=interpolateKnots(route.drivingTrack,s);
  if(fromKyodo(s)<fromKyodo(switchStart)||toNoborito(s)<-58)return [s,local];
  if(turnout&&s<=switchEnd)return [s,interpolateKnots(turnout.knots,s)];
  const merge=step((s-switchStart)/(switchEnd-switchStart))*step((toNoborito(s)+58)/58);
  return [s,local+(interpolateKnots(destination.knots,s)-local)*merge];
 });
 const stationLayouts={...route.stationLayouts};
 for(const {name,s} of stations){
  if(fromKyodo(s)<0||toNoborito(s)<0)continue;
  const layout=stationLayouts[name];
  if(!layout?.platforms?.length)continue;
  const x=interpolateKnots(drivingTrack,s);
  const chosen=layout.platforms.find(p=>{
   if(Math.abs(p.height??0)>.3)return false;
   const l=interpolateKnots(p.edges,0,1),r=interpolateKnots(p.edges,0,2);
   return Math.min(Math.abs(x-l),Math.abs(x-r))<=2;
  });
  const platforms=layout.platforms.map(p=>({...p,boarding:p===chosen}));
  if(!chosen){
   const other=route.neighborTracks.filter(t=>t.knots[0][0]<=s&&t.knots.at(-1)[0]>=s)
    .map(t=>interpolateKnots(t.knots,s)).filter(v=>v<x-2.9).sort((a,b)=>b-a)[0]??x-8;
   const left=Math.max(x-7,other+1.55);
   const start=-205,end=16;
   platforms.push({...platform(start,end,left,x-1.55,true),edges:[start,0,end].map(d=>{
    const dx=interpolateKnots(drivingTrack,s+d)-x;
    return [d,left+dx,x-1.55+dx];
   })});
  }
  stationLayouts[name]={...layout,platforms};
 }
 const local={knots:route.drivingTrack,direction:'scenery'};
 return applyDoorSides({...route,drivingTrack,stationLayouts,neighborTracks:[...route.neighborTracks,local]});
}

// The BVE points already describe the rail gradient. Lower the ground datum
// below its viaducts and let FinalWorld put the deck back at rail level.
export function prepareOdakyuViaduct(route){
 const stations=route.sceneryStations??route.stations;
 const station=name=>stations.find(s=>s.name===name)?.s;
 const anchors=(a,b,before,after)=>{
  const first=station(a),last=station(b);
  return Number.isFinite(first)&&Number.isFinite(last)?
   [Math.min(first,last)-before,Math.max(first,last)+after]:null;
 };
 const sections=[
  [anchors('代々木上原','代々木上原',260,185),6],
  [anchors('梅ヶ丘','祖師ヶ谷大蔵',145,290),7],
  [anchors('喜多見','登戸',140,320),7],
 ].filter(([range])=>range);
 if(!sections.length)return route;
 const seijo=station('成城学園前');
 const structures=Number.isFinite(seijo)?[...route.structures,
  {kind:'tunnel',sStart:seijo-215,sEnd:seijo+85,source:'成城学園前の掘割上部を覆う駅施設'},
 ]:route.structures;
 const ease=x=>{const t=Math.max(0,Math.min(1,x));return t*t*(3-2*t);};
 const clearance=s=>{
  if(structures.some(r=>r.kind==='tunnel'&&s>=r.sStart&&s<=r.sEnd))return 0;
  return Math.max(0,...sections.map(([[a,b],h])=>h*Math.min(ease((s-a+150)/150),ease((b+150-s)/150))));
 };
 const elevatedTrack=route.points.map(([s])=>[s,clearance(s)]);
 const points=route.points.map(([s,x,z,y])=>[s,x,z,y-clearance(s)]);
 return {...route,structures,points,elevatedTrack};
}
