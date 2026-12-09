import test from 'node:test';
import assert from 'node:assert/strict';
import {existsSync,readFileSync} from 'node:fs';
import {LocalTrainAudio} from '../dist/final-audio.js';
import {driverWordRefs} from '../dist/station-voice.js';
import {timingPreloadRefs} from '../dist/station-timing.js';

test('Shonan and Tsurumi driver calls only use the four supplied se_wav folders',()=>{
 for(const [id,line,count] of [['shonan','shonan',15],['shonan-north','shonan',15],['tsurumi','tsurumi',3],
  ...['ogimachi','ogimachi-up','okawa','okawa-up'].map(branch=>['tsurumi-'+branch,'tsurumi',3])]){
  const route=JSON.parse(readFileSync(new URL('../dist/assets/final/'+id+'-route.json',import.meta.url)));
  const audio=Object.create(LocalTrainAudio.prototype);
  audio.recipe={id:'e233'};
  audio.currentCarCount=count;
  audio.queueDriverCalls=refs=>refs.filter(Boolean);
  audio.configureDriverRoute(route,line);

  const refs=[...timingPreloadRefs(line,route.stations),...driverWordRefs(line,['doorsClosed','departure','checkOkay']),
   ...audio.callDriver('doorsClosed','departure','stationStop'),...audio.callSlowRestriction(40),
   ...audio.callRestriction(120),...audio.callRestriction(null),...audio.callRouteCue('signal',1)];
  assert.equal(audio.driverCallRef('unknown'),null);
  assert.equal(audio.callRouteCue('signal',99).length,0);
  for(const station of route.stations){
   refs.push(...audio.callStation('approach',station),...audio.callStation('departure',station));
   if(line==='shonan'||line==='tsurumi'){
    audio.departureStationName=station.name;
    const departure=audio.callDriver('doorsClosed','departure');
    assert.deepEqual(departure.map(ref=>ref.driverVoiceFile.split('/').at(-1)),[
     'dv1_tojime1.wav','dv1_signalBs.wav',
     audio.stationRefs('approach',station)[0].driverVoiceFile.split('/').at(-1),
     'dv1_dept.wav'
    ]);
    assert.equal(audio.callStation('departure',station).length,0);
    refs.push(...departure);
   }
   for(const kind of ['pass','arrival'])for(const seconds of [0,45,-75,360]){
    const timing=audio.callStationTiming(kind,station,seconds);
    assert(timing.length>=2);
    refs.push(...timing);
   }
  }

  for(const {driverVoiceFile:file} of refs){
   assert.match(file,/\/se-wav\/(kanko_syo|kanko_com0|kanko_time0|kanko_turu)\//);
   assert(existsSync(new URL('../dist/'+file.slice(2),import.meta.url)),file);
  }
 }
});

