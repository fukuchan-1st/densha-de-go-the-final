import test from 'node:test';import assert from 'node:assert/strict';
import {readFile,readdir} from 'node:fs/promises';
import {makeServiceRoute} from '../dist/train-selection.js';
import {interpolateKnots} from '../dist/track-layout.js';
import {CHUO_WEST_SECTIONS,CHUO_WEST_SOURCES,prepareChuoWestStations} from '../dist/chuo-west-station-layouts.js';
import {recipeSpeedDigit} from '../dist/final-panel.js';

const dir=new URL('../dist/assets/final/',import.meta.url);
const read=async name=>JSON.parse(await readFile(new URL(name,dir),'utf8'));
const files=(await readdir(dir)).filter(f=>/^(chuo-west|shinano-west).*-route\.json$/.test(f));
const routes=await Promise.all(files.map(read));

test('中央西線の全シナリオで、駅のホームの側が元シナリオのドア側と一致する(順方向・逆方向)',()=>{
 let checked=0;
 for(const source of routes){
  const r=prepareChuoWestStations(source);
  for(const a of r.chuoWestStationAudit){
   const st=source.stations.find(s=>s.name===a.name);
   assert.ok(a.door,`${source.id} ${a.name}: 自列車の線路に接するホームがない`);
   assert.equal(a.door,st.doorSide,`${source.id} ${a.name}`);
   checked++;
  }
 }
 assert.ok(checked>150,String(checked));
});

test('ホームは線路から 1.45 m 以上離れ、資料どおりの面数になる',()=>{
 const faces={'金山':1,'鶴舞':2,'千種':1,'大曽根':1,'新守山':2,'春日井':2,'神領':2,'高蔵寺':3,'定光寺':2,'古虎渓':2,'多治見':3};
 for(const source of routes){
  const r=prepareChuoWestStations(source);
  for(const st of r.sceneryStations){
   const lay=r.stationLayouts[st.name];if(!lay?.chuoWestDiagram)continue;
   if(faces[st.name])assert.equal(lay.platforms.length,faces[st.name],`${source.id} ${st.name}`);
   const rails=[0,...source.neighborTracks.filter(t=>!/^wire/i.test(t.key??'')&&Math.abs(t.height??0)<1&&t.knots[0][0]<=st.s&&t.knots.at(-1)[0]>=st.s).map(t=>interpolateKnots(t.knots,st.s))];
   for(const p of lay.platforms)for(const x of rails)assert.ok(x<=p.edges[0][1]-1.45||x>=p.edges[0][2]+1.45,`${source.id} ${st.name} ${x}`);
  }
 }
});

test('島式・相対式の代表駅と、逆方向(しなの号)での左右反転',()=>{
 const down=prepareChuoWestStations(routes.find(r=>r.id==='chuo-west-1607m'));
 const up=prepareChuoWestStations(routes.find(r=>r.id==='shinano-west-1002m'));
 const door=(r,name)=>r.stations.find(s=>s.name===name).doorSide;
 for(const name of ['金山','千種','大曽根'])assert.equal(door(down,name),'right',name);
 for(const name of ['鶴舞','神領'])assert.equal(door(down,name),'left',name);
 assert.equal(door(up,'千種'),'right');assert.equal(door(up,'鶴舞'),'left');
 // 千種(島式): ホームは下り線と上り線の間にある。
 const island=down.stationLayouts['千種'].platforms[0].edges[0];
 assert.ok(island[1]>0&&island[2]>5,JSON.stringify(island));
 for(const name of Object.keys(CHUO_WEST_SECTIONS))assert.match(CHUO_WEST_SOURCES[name],/^https:\/\/ja\.wikipedia\.org\/wiki\//);
});

test('運行用の路線準備でも中央西線のホームが置かれる',async()=>{
 const route=routes.find(r=>r.id==='chuo-west');
 const r=makeServiceRoute(route,'315','普通 137M',{from:'名古屋',to:'高蔵寺',pattern:'source'});
 assert.ok(r.stationLayouts['千種']?.chuoWestDiagram);
 assert.equal(r.stations.find(s=>s.name==='千種').doorSide,'right');
});

test('315系・211系5000番台の運転台: プラグイン番号の計器が取り込まれている',async()=>{
 const recipes=await read('vehicle-recipes.json'),manifest=await read('vehicles/manifest.json');
 const train=id=>recipes.trains.find(t=>t.id===id);
 const c315=train('315'),c211=train('211-5000');
 const speed=c315.panel.elements.find(e=>e.subject==='ats216');
 assert.equal(c315.subjectMappings.vehicle.ats216,'speedKmh');
 assert.equal(speed.maximum,160);assert.equal(speed.initialangle,-120);assert.equal(speed.lastangle,120);
 for(const s of ['ats116','ats117','ats122','ats123','ats217','ats218','ats219','ats19'])assert.ok(c315.panel.elements.some(e=>e.subject===s),s);
 assert.deepEqual(c315.panel.speedDigits.ats217,{place:100,blankLeading:true});
 assert.equal(c211.subjectMappings.vehicle.ats240,'speedGaugeAngleEncoded');
 assert.deepEqual(c211.panel.calibratedNeedles.ats240.angleKnots.at(-1),[140,120]);
 for(const s of ['ats115','ats118','ats120','ats121'])assert.ok(c211.panel.elements.some(e=>e.subject===s),s);
 for(const id of ['315','211-5000'])for(const e of train(id).panel.elements)for(const ref of [e.image,e.nightImage].filter(Boolean))assert.ok(manifest.trains[id][String(ref.entryIndex)],`${id} ${ref.entryName}`);
 assert.equal(recipeSpeedDigit({place:100,blankLeading:true},87),null);
 assert.equal(recipeSpeedDigit({place:10,blankLeading:true},87),8);
 assert.equal(recipeSpeedDigit({place:1},87),7);
});

test('211系5000番台は運転台を一枚絵で描き、315系の手描き速度針は残っていない',async()=>{
 const source=await readFile(new URL('../dist/final-panel.js',import.meta.url),'utf8');
 assert.match(source,/'211-5000':\{crop:\{[^}]+\},fullImage:true\}/);
 assert.doesNotMatch(source,/viewOrigin:\{x:800,y:240\}/);
 assert.doesNotMatch(source,/recipe\.id==='315'/);
});
