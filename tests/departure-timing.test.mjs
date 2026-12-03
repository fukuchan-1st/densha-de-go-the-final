import test from 'node:test';
import assert from 'node:assert/strict';
import {departureCueDuration,departureCueFor,departureCueReady,doorClosingDelay,playDepartureCue,stopDepartureCue} from '../dist/departure-timing.js';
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

test('長い発車合図の開始を前倒しし、途中で打ち切らない',async()=>{
 const route={id:'example',stations:[{name:'始発',departureSound:'recording'}]};
 const cue=departureCueFor(route,'6050','普通',0,true);
 const events=[],calls=[];
 let finishAnnouncement;
 const audio={
  driverRoute:route,
  playDepartureCue(cue){return playDepartureCue(this,cue);},
  cancelDepartureCue(){stopDepartureCue(this);},
  routeAnnouncementDuration(){return 18;},
  effectDuration(){return 1.5;},
  playRouteAnnouncement(id,key,signal){
   return new Promise(resolve=>{finishAnnouncement=()=>resolve(!signal.aborted);});
  },
  playEffect(name){calls.push(name);},
 };
 recordReplayAudio(audio,()=>({event:(...event)=>events.push(event)}),()=>({elapsed:24}));
 const seconds=await departureCueDuration(audio,cue);
 assert.equal(seconds,19.5);
 assert.equal(departureCueReady({seconds,started:false},20),false);
 assert.equal(departureCueReady({seconds,started:false},19.65),true);
 const playback=audio.playDepartureCue(cue).then(()=>audio.playEffect('close'));
 assert.deepEqual(calls,[]);
 finishAnnouncement();
 await playback;
 assert.deepEqual(calls,['whistle','close']);
 assert.deepEqual(events.map(([method])=>method),['playDepartureCue','playEffect']);
});
