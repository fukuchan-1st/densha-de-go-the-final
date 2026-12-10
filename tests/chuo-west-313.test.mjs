import test from 'node:test';import assert from 'node:assert/strict';
import {readFile,access} from 'node:fs/promises';
import {stationVoiceData} from '../dist/station-voice-data.js?v=173';
import {timingVoiceData} from '../dist/timing-voice-data.js?v=173';
import {boardingDoorSide} from '../dist/local-bve-routes.js?v=173';

const dir=new URL('../dist/assets/final/',import.meta.url);
const json=async name=>JSON.parse(await readFile(new URL(name,dir),'utf8'));

test('313系: 運転台の計器(JR東海プラグイン番号)と収録音がそろい、普通・快速が選べる',async()=>{
 const recipes=await json('vehicle-recipes.json'),manifest=await json('vehicles/manifest.json');
 const train=recipes.trains.find(t=>t.id==='313');
 assert.ok(train,'313 のレシピがない');
 const subjects=new Set(train.panel.elements.map(e=>e.subject));
 for(const s of ['kmph','bc','mr','ats40','ats30','ats2','ats6'])assert.ok(subjects.has(s),s);
 assert.equal(train.subjectMappings.vehicle.ats40,'powerIndex');assert.equal(train.subjectMappings.vehicle.ats30,'brakeIndex');
 for(const file of Object.values(manifest.trains['313']).map(x=>x.file??x))await access(new URL('vehicles/313/'+file,dir));
 const services=(await json('chuo-west-services.json')).filter(r=>r[1]==='313');
 assert.deepEqual(services.map(r=>r[2]),['普通 637M','普通 5771M','快速 2705M']);
 for(const [route] of services)await access(new URL(route+'-route.json',dir));
});

test('中央西線の喚呼: 駅名40駅と kanko_com1・kanko_time1 の音声ファイルがすべてある',async()=>{
 const data=stationVoiceData['chuo-west'];
 assert.equal(data.bank,'se-wav-dv2');
 assert.equal(Object.keys(data.stations).length,40);
 for(const name of ['名古屋','多治見','中津川','木曽福島','塩尻'])assert.ok(data.stations[name],name);
 const files=new Set();
 const walk=v=>{if(typeof v==='string'){if(/\.(mp3|wav)$/.test(v))files.add(v);}else if(v&&typeof v==='object')Object.values(v).forEach(walk);};
 walk(data);walk(timingVoiceData['se-wav-dv2']);
 assert.ok(files.size>150,String(files.size));
 for(const f of files)await access(new URL('driver-voice/'+f,dir));
});

test('延長区間のドア側は、下り列車が着く乗降ホームの側になる',()=>{
 const route={drivingTrack:[[0,-4.2],[1000,-4.2]],stationLayouts:{恵那:{platforms:[{boarding:true,edges:[[-220,-11.7,-5.75],[20,-11.7,-5.75]]}]}}};
 assert.equal(boardingDoorSide(route,{name:'恵那',s:500,doorSide:'right'}),'left');
 assert.equal(boardingDoorSide(route,{name:'なし',s:500,doorSide:'right'}),'right');
});
