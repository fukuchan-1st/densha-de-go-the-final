import test from 'node:test';
import assert from 'node:assert/strict';
import {departureCueFor,doorClosingDelay,playDepartureCue,stopDepartureCue} from '../dist/departure-timing.js';
import {recordReplayAudio} from '../dist/replay-store.js';

test('戸閉音の長さから定刻に戸閉完了する時刻を決める',()=>{
 const route={id:'yagan',publishedSchedule:{departureAnchors:true},stations:[{s:0},{s:300}]};
 const run={startIndex:0,next:1,startingDeparture:true,dwell:15,doorClosingSeconds:3.5,
  clockStart:3600,elapsed:20,scoreVehicleSpec:{departureTimes:{0:3630}}};
 assert.equal(doorClosingDelay(run,route),6.5);
 run.elapsed=26.5;
 assert.equal(doorClosingDelay(run,route),0);
 run.dwell=10;
 assert.equal(doorClosingDelay(run,route),5);
});

test('戸閉時にメロディを打ち切り、後続の合図で発車を遅らせない',async()=>{
 const route={id:'example',stations:[{name:'始発',departureSound:'recording'}]};
 const cue=departureCueFor(route,'6050','普通',0,true);
 const events=[],calls=[];
 const audio={
  driverRoute:route,
  playDepartureCue(cue){return playDepartureCue(this,cue);},
  cancelDepartureCue(){stopDepartureCue(this);},
  playRouteAnnouncement(id,key,signal){
   return new Promise(resolve=>signal.addEventListener('abort',()=>resolve(false),{once:true}));
  },
  playEffect(name){calls.push(name);},
 };
 recordReplayAudio(audio,()=>({event:(...event)=>events.push(event)}),()=>({elapsed:24}));
 const playback=audio.playDepartureCue(cue);
 audio.cancelDepartureCue();
 audio.playEffect('close');
 await playback;
 assert.equal(cue.lead,15);
 assert.deepEqual(calls,['close']);
 assert.deepEqual(events.map(([method])=>method),['playDepartureCue','cancelDepartureCue','playEffect']);
});
