// The panorama green car is confined to the six-car 383 base formation.
export function panoramaAtFront(route={}){
 const stations=route.sceneryStations??route.stations??[];
 for(const name of ['長野','白馬','京都','松本']){const st=stations.find(s=>s.name===name);if(st)return st.s>=(stations[0].s+stations.at(-1).s)/2;}
 return true;
}
export function carVariant(model,id,index,count,{panoramaAtFront:front=true}={}){
 const formation=model.formations?.[count]??model.formation;
 if(model.reversePanoramaFormation&&[6,8,10].includes(count)&&formation&&!front){
  const role=formation[count-1-index];
  return {role,rotation:(model.roleRotations?.[role]??0)+Math.PI};
 }
 let role=formation?.length===count?formation[index]:index===0?'head':index===count-1?'tail':!model.rtm||model.variants?.middle?'middle':'tail';
 let rotation=index===count-1&&count>1?(model.tailRotation??model.frontRotation??(['e233','211','221'].includes(id)?Math.PI:0)):(model.frontRotation??(['e233','211','221'].includes(id)?Math.PI:0));
 if(id==='701'&&index===count-1&&count>1)rotation+=Math.PI;
 if(id==='6050'&&count>2){role=index%2===0?'head':'tail';rotation=index%2===0?(model.frontRotation??0):(model.tailRotation??Math.PI);}
 if(id==='383'&&!model.reversePanoramaFormation&&count===6&&model.variants.panorama&&index===(front?0:count-1)){role='panorama';rotation=(model.panoramaRotation??Math.PI)+(front?0:Math.PI);}
 if(id==='e131'&&!formation){role=index%3===0?'head':index%3===1?'middle':'tail';rotation=Math.PI;}
 return {role,rotation:(model.roleRotations?.[role]??rotation)+(model.reverseTail&&index===count-1&&count>1?Math.PI:0)};
}
