import {joinRoutes,reverseRoute,samplePoint,sliceRoute} from './service-routes.js?v=177';
import {interpolateKnots} from './track-layout.js?v=177';

// 延長区間(塩尻発データを反転)の駅は、元の上り列車のドア側が残っている。下り列車が実際に
// 着く乗降ホーム(反転後に置かれたホーム)の側をドア側にする。
export function boardingDoorSide(route,station){
 const platform=route.stationLayouts?.[station.name]?.platforms?.find(p=>p.boarding);
 if(!platform)return station.doorSide;
 const drive=route.drivingTrack?.length?interpolateKnots(route.drivingTrack,station.s):0;
 return (platform.edges[0][1]+platform.edges[0][2])/2>drive?'right':'left';
}

const clock=s=>typeof s==='number'?s:s?.split(':').reduce((n,v)=>n*60+Number(v),0);
const mainStops=new Set(['長野','篠ノ井','松本']);
const northernMinutes={長野:66,篠ノ井:58,松本:11};

function throughShinano(north,west,option){
 const origin=clock(west.stations[0].departure);
 const northStations=north.stations.map(st=>{
  const {arrival,departure,startTime,passTime,arrivalSound,departureSound,...rest}=st;
  const minutes=northernMinutes[st.name];
  if(!mainStops.has(st.name))return {...rest,sourcePass:true};
  const time=origin-minutes*60;
  return {...rest,sourcePass:false,arrival:st.name==='長野'?null:time-(st.name==='松本'?60:30),
   departure:time,...(st.name==='長野'?{startTime:time-30}:{})};
 });
 const route=joinRoutes([{...north,stations:northStations},west],west.id.replace('-west','-through'),'篠ノ井線・中央西線');
 // The route audio after Shiojiri references the source files with its original ID.
 route.soundEvents=west.soundEvents.map(event=>({...event,s:event.s+north.length}));
 route.announcementBase=west.announcementBase;
 route.announcementFiles=west.announcementFiles;
 route.stations=route.stations.map(st=>{
  const [x,z,height]=samplePoint(route.points,st.s);
  return {...st,x,z,height};
 });
 route.sceneryStations=route.stations;
 route.leftTrafficVersion=5;
 route.proceduralBuildings=true;
 route.roadAsset=undefined;
 route.drivingTrack=undefined;
 route.line='chuo-west';
 route.serviceSpeedKmh=130;
 route.night=west.night;
 route.sceneryRegion='kiso';
 route.geometryQuality='長野〜塩尻は既存線形、塩尻〜名古屋は提供BVE線形。塩尻で接続。';
 const station=route.stations.find(st=>st.name==='中津川');
 if(station)route.limits.push({sStart:north.length,sEnd:station.s,kmh:120});
 return [route,[route.id,'383',option[2],{...option[3],from:'長野',to:'名古屋'}]];
}

function extendChuoDown(source,reverse,entry){
 const terminus=entry[1]==='383'?'塩尻':'中津川';
 const last=source.stations.at(-1);
 const continuation=sliceRoute(reverse,last.name,terminus);
 const departure=clock(last.departure??last.arrival)+30;
 const express=entry[1]==='383',rapid=entry[2].startsWith('快速');
 const listedStops=new Set(['恵那','中津川','木曽福島','塩尻']);
 const skippedStops=new Set(['定光寺','古虎渓']);
 let prev=0,time=departure;
 const stations=continuation.stations.map((station,index)=>{
  if(!index)return {...last,s:0,departure};
  station={...station,doorSide:boardingDoorSide(continuation,station)};
  const name=station.name,final=name===terminus;
  const sourcePass=station.displayOnly||(!final&&(express?!listedStops.has(name):rapid&&skippedStops.has(name)));
  time+=Math.ceil((station.s-prev)/(express?24:21)/5)*5;
  prev=station.s;
  if(sourcePass)return {...station,sourcePass:true,passTime:time};
  const arrival=time;
  time+=30;
  return {...station,sourcePass:false,arrival,departure:final?null:time};
 });
 const route=joinRoutes([source,{...continuation,stations}],source.id,source.name);
 if(continuation.drivingTrack?.length){
  const boundary=source.length;
  const approach=(source.drivingTrack??[[0,0],[boundary,0]]).filter(([s])=>s<=boundary);
  const ramp=continuation.drivingTrack.filter(([s])=>s>0).map(([s,offset])=>{
   const t=Math.min(1,s/160);
   return [boundary+s,offset*t*t*(3-2*t)];
  });
  route.drivingTrack=[...approach,...ramp];
 }
 route.direction='名古屋 → '+terminus;
 route.stations=route.stations.map(st=>{
  const [x,z,height]=samplePoint(route.points,st.s);
  return {...st,x,z,height};
 });
 route.sceneryStations=route.stations;
 route.soundEvents=source.soundEvents;
 route.announcementBase=source.announcementBase;
 route.announcementFiles=source.announcementFiles;
 route.leftTrafficVersion=5;
 route.extendedChuoDown=true;
 route.geometryQuality='提供BVEの名古屋発と塩尻発の線形を接続。延長区間は塩尻発の線形を反転。';
 return [route,[...entry.slice(0,3),{...entry[3],to:terminus,sourceTerminal:entry[3].to}]];
}

export function attachLocalBveRoutes(routes,choices,north,definitions,availableVehicles){
 const add=(line,entry)=>{
  if(!routes.has(entry[0])||!availableVehicles.has(entry[1]))return;
  (choices[line]??=[]).push(entry);
 };
 for(const entry of definitions.shinano??[]){
  const west=routes.get(entry[0]);
  if(!west||!north||!availableVehicles.has('383'))continue;
  const [route,full]=throughShinano(north,west,entry);
  routes.set(route.id,route);
  add('chuo',full);
 }
 const reference=routes.get('shinano-west-1012m')??routes.get(definitions.shinano?.[0]?.[0]);
 const reverse=reference&&reverseRoute(reference);
 for(const entry of definitions['chuo-west']??[]){
  const source=routes.get(entry[0]);
  if(reverse&&source?.stations[0]?.name==='名古屋'&&reverse.stations.some(st=>st.name===source.stations.at(-1).name)){
   const [route,choice]=extendChuoDown(source,reverse,entry);
   routes.set(route.id,route);
   add('chuo',choice);
  }else add('chuo',entry);
 }
 for(const entry of definitions.meitetsu??[])add('meitetsu',entry);
}
