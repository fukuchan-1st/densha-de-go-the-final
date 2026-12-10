import {interpolateKnots} from './track-layout.js?v=169';

// 中央西線(名古屋〜多治見)の駅構造。
// 線路そのものは提供BVEの線形(neighborTracks)にすでに入っているので、ここではホームだけを置く。
// 各駅の並びは「下り(名古屋→多治見)の運転士から見て左→右」で書く。
//  D/U 下り/上り本線、d/u 下り/上り側の副本線(待避線)、s その他の線路(中線・副本線・他線)、
//  P ホーム(P:8 のように幅を付けられる。端のホームの既定幅は 4.5 m)。
// 書いた並びを、駅位置で実際に並んでいるBVEの線路へ順番どおりに当てはめ、ホームの縁を線路から 1.55 m に置く。
// 逆方向(しなの号の塩尻→名古屋など)は左右を反転して同じ表を使うので、ホームは常に正しい側に来る。
// 参考: 日本語版ウィキペディア各駅記事の「駅構造」節(2026年12月閲覧)。URL は CHUO_WEST_SOURCES。
export const CHUO_WEST_SECTIONS={
 '名古屋':null, // 中央線 7〜10番線と東海道線が並ぶ大駅。BVEの線路間隔(7 m 以上空く所が島式ホーム)から置く。
 '金山':'D P U', // 島式1面2線(掘割)
 '鶴舞':'P D U P', // 相対式2面2線(高架)
 '千種':'D P U', // 島式1面2線(掘割)
 '大曽根':'d D P U u', // 島式1面2線、上下それぞれの外側にホームのない待避線
 '新守山':'d P D u P U', // 島式2面4線(1・3番線が副本線)
 '勝川':'D P:9 s s P:9 U', // 2面2線(高架)。島式2面4線の設計で中央2線が未敷設のため、ホームは各線路の内側
 '春日井':'P D s U P:8', // 単式1面1線+島式1面2線(3番線は撤去済み)、1・2番線の間に中線
 '神領':'s P D U P', // 単式1面1線+島式1面2線
 '高蔵寺':'D P s P s U P:8 s', // 3面5線: 下り本線|島|5番線|島|3番線(上り待避)・上り本線|島|1番線(愛知環状鉄道)
 '定光寺':'P D U P', // 相対式2面2線
 '古虎渓':'P D U P', // 相対式2面2線
 '多治見':'s P s D P s s U P' // 単式1面1線+島式2面4線(5番線=太多線、1・2番線の間にホームのない副本線)
};
export const CHUO_WEST_SOURCES={
 '名古屋':'https://ja.wikipedia.org/wiki/名古屋駅','金山':'https://ja.wikipedia.org/wiki/金山駅_(愛知県)',
 '鶴舞':'https://ja.wikipedia.org/wiki/鶴舞駅','千種':'https://ja.wikipedia.org/wiki/千種駅',
 '大曽根':'https://ja.wikipedia.org/wiki/大曽根駅','新守山':'https://ja.wikipedia.org/wiki/新守山駅',
 '勝川':'https://ja.wikipedia.org/wiki/勝川駅','春日井':'https://ja.wikipedia.org/wiki/春日井駅_(JR東海)',
 '神領':'https://ja.wikipedia.org/wiki/神領駅','高蔵寺':'https://ja.wikipedia.org/wiki/高蔵寺駅',
 '定光寺':'https://ja.wikipedia.org/wiki/定光寺駅','古虎渓':'https://ja.wikipedia.org/wiki/古虎渓駅',
 '多治見':'https://ja.wikipedia.org/wiki/多治見駅'
};
const ORDER=Object.keys(CHUO_WEST_SECTIONS);
const SHORT={'定光寺':170,'古虎渓':170};
const CLEAR=1.55,SIDE=4.5;
const keyName=name=>name==='山王'||name==='山王(信)'?null:name;

export function isChuoWestRoute(route){
 return route?.line==='chuo-west'||/^(chuo-west|shinano-west|shinano-through)/.test(route?.id??'');
}

export function parseChuoWestSection(text){
 return text.trim().split(/\s+/).map(token=>token[0]==='P'?{kind:'P',width:Number(token.split(':')[1])||null}:{kind:'T',role:token});
}

// 駅位置で走行線に並ぶ線路(架線・別の高さの線は除く)。x は線路の右向き。
function railsAt(route,s){
 const rails=[{x:0,own:true}];
 for(const t of route.neighborTracks??[]){
  if(!t.knots?.length||/^wire/i.test(t.key??'')||t.knots[0][0]>s||t.knots.at(-1)[0]<s)continue;
  const height=t.heightKnots?.length?interpolateKnots(t.heightKnots,s):(t.height??0);
  if(Math.abs(height)>1)continue;
  const x=interpolateKnots(t.knots,s);
  if(Math.abs(x)<=40)rails.push({x,key:t.key});
 }
 rails.sort((a,b)=>a.x-b.x);
 // 同じ位置に重なる線(分岐の途中など)は1本にまとめる。自列車の線を残す。
 return rails.filter((r,i)=>!rails.some((o,j)=>j!==i&&Math.abs(o.x-r.x)<.8&&(o.own||(!r.own&&j<i))));
}

// 並びの線路を実際の線路へ順番どおりに当てはめる(動的計画法)。
export function matchSection(tokens,xs,ownIndex){
 const tracks=tokens.map((t,i)=>({...t,i})).filter(t=>t.kind==='T');
 const n=tracks.length,m=xs.length,EXTRA=4,skip=k=>/^[DU]$/.test(tracks[k].role)?8:4;
 const skipped=(a,b)=>{let c=0;for(let k=a+1;k<b;k++)c+=skip(k);return c;};
 const platformBetween=(a,b)=>tokens.slice(tracks[a].i+1,tracks[b].i).some(t=>t.kind==='P');
 const gapCost=(a,b,g)=>{
  if(b-a>1)return 0;
  if(platformBetween(a,b))return g<6.5?5*(6.5-g):g>17?.5*(g-17):0;
  return g>6.8?.4*(g-6.8):0;
 };
 const dp=Array.from({length:n},()=>new Array(m).fill(Infinity)),back=Array.from({length:n},()=>new Array(m).fill(null));
 for(let k=0;k<n;k++)for(let j=0;j<m;j++){
  dp[k][j]=skipped(-1,k);
  for(let a=0;a<k;a++)for(let b=0;b<j;b++){
   if(!Number.isFinite(dp[a][b]))continue;
   const cost=dp[a][b]+skipped(a,k)+EXTRA*(j-b-1)+gapCost(a,k,xs[j]-xs[b]);
   if(cost<dp[k][j]){dp[k][j]=cost;back[k][j]=[a,b];}
  }
 }
 let best=null;
 for(let k=0;k<n;k++)for(let j=0;j<m;j++){
  let cost=dp[k][j]+skipped(k,n);
  const chain=[];let at=[k,j];while(at){chain.push(at);at=back[at[0]][at[1]];}
  if(!chain.some(([,r])=>r===ownIndex))cost+=40;
  if(!best||cost<best.cost)best={cost,chain};
 }
 const rail=new Array(n).fill(null);
 for(const [k,j]of best.chain)rail[k]=j;
 return {tracks,rail,cost:best.cost};
}

function platformsFromSection(text,xs,ownIndex,length){
 const tokens=parseChuoWestSection(text),{tracks,rail}=matchSection(tokens,xs,ownIndex);
 const at=k=>rail[k]==null?null:xs[rail[k]];
 const roles=new Map(),plats=[];
 tracks.forEach((t,k)=>{if(rail[k]!=null)roles.set(rail[k],t.role);});
 tokens.forEach((token,i)=>{
  if(token.kind!=='P')return;
  const left=tracks.filter(t=>t.i<i).length-1,right=left+1;
  const lx=left>=0?at(left):null,rx=right<tracks.length?at(right):null;
  const width=token.width??SIDE;
  let lo,hi;
  if(lx!=null&&rx!=null){lo=lx+CLEAR;hi=rx-CLEAR;}
  else if(lx!=null){lo=lx+CLEAR;hi=lo+width;const next=xs.find(x=>x>lx+.5);if(next!=null)hi=Math.min(hi,next-CLEAR);}
  else if(rx!=null){hi=rx-CLEAR;lo=hi-width;const prev=[...xs].reverse().find(x=>x<rx-.5);if(prev!=null)lo=Math.max(lo,prev+CLEAR);}
  else return;
  if(hi-lo>=2)plats.push([lo,hi]);
 });
 return {plats,roles};
}

function platformsFromGaps(xs){
 const plats=[];
 for(let i=1;i<xs.length;i++){const g=xs[i]-xs[i-1];if(g>=7&&g<=16)plats.push([xs[i-1]+CLEAR,xs[i]-CLEAR]);}
 return {plats,roles:new Map()};
}

export function prepareChuoWestStations(route){
 if(!isChuoWestRoute(route))return route;
 const all=(route.sceneryStations??route.stations).filter(st=>!st.displayOnly&&keyName(st.name)&&st.name in CHUO_WEST_SECTIONS);
 if(!all.length)return route;
 // 下り(名古屋→多治見)向きなら +1。逆向き(塩尻→名古屋)の路線は左右を反転して表を当てる。
 const rank=st=>ORDER.indexOf(st.name);
 const ordered=all.length>1?all:[...all,...(route.stations.filter(st=>ORDER.includes(st.name)&&st!==all[0]))];
 const sign=ordered.length>1&&rank(ordered.at(-1))<rank(ordered[0])?-1:1;
 const layouts={...route.stationLayouts},doors=new Map(),audit=[];
 for(const st of all){
  const rails=railsAt(route,st.s),down=rails.map(r=>({...r,x:sign*r.x})).sort((a,b)=>a.x-b.x);
  const xs=down.map(r=>r.x),ownIndex=down.findIndex(r=>r.own),text=CHUO_WEST_SECTIONS[st.name];
  const length=SHORT[st.name]??220,p0=-length+18,p1=18;
  const {plats,roles}=text?platformsFromSection(text,xs,ownIndex,length):platformsFromGaps(xs);
  const platforms=plats.map(([lo,hi])=>{const a=sign*lo,b=sign*hi;return {edges:[[p0,Math.min(a,b),Math.max(a,b)],[p1,Math.min(a,b),Math.max(a,b)]],roof:[p1-length*.6-4,p1-6],boarding:false,chuoWestDiagram:true};});
  // 両側にホームがある線(高蔵寺5番線など)は、元シナリオのドア側を優先する。
  const sideOf=p=>(p.edges[0][1]+p.edges[0][2])/2>0?'right':'left';
  const board=platforms.map(p=>({p,d:Math.min(Math.abs(p.edges[0][1]),Math.abs(p.edges[0][2]))})).filter(c=>c.d<2.2).sort((a,b)=>(sideOf(a.p)===st.doorSide?0:1)-(sideOf(b.p)===st.doorSide?0:1)||a.d-b.d)[0];
  if(board){board.p.boarding=true;doors.set(st.name,sideOf(board.p));}
  else if(!st.sourcePass&&!st.passOnly){
   // 停車するのに隣にホームが無い場合(資料と線形が食い違う駅)は、元シナリオのドア側に単式ホームを置く。
   const right=st.doorSide==='right',lo=right?CLEAR:-CLEAR-SIDE,hi=right?CLEAR+SIDE:-CLEAR;
   platforms.push({edges:[[p0,lo,hi],[p1,lo,hi]],roof:[p1-length*.6-4,p1-6],boarding:true,chuoWestDiagram:true,fallback:true});
  }
  layouts[st.name]={platforms,layoutSource:CHUO_WEST_SOURCES[st.name],diagramSection:text??'線路間隔から推定',stopTrack:roles.get(ownIndex)??null,chuoWestDiagram:true};
  audit.push({name:st.name,section:text,stopTrack:roles.get(ownIndex)??null,rails:xs.map(x=>Math.round(x*10)/10),platforms:platforms.length,door:doors.get(st.name)??null,sourceDoor:st.doorSide??null});
 }
 const door=st=>doors.has(st.name)?{...st,doorSide:doors.get(st.name)}:st;
 return {...route,stationLayouts:layouts,stations:route.stations.map(door),sceneryStations:(route.sceneryStations??route.stations).map(door),chuoWestStationAudit:audit};
}
