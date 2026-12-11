import {joinRoutes,sliceRoute,reverseRoute,orientRoute} from './service-routes.js?v=179';
import {selectTokaidoServiceTrack} from './tokaido-service-track.js?v=179';
import {prepareMeitetsuBranch} from './meitetsu-branch-layouts.js?v=179';
const item=(route,vehicle,service,from,to,extra={})=>[route,vehicle,service,{from,to,...extra}];
const MISUZU_EAST=['川岸','岡谷','みどり湖','塩尻','広丘','村井','平田','南松本','松本','田沢','明科','西条','坂北','聖高原','冠着','姨捨','稲荷山','篠ノ井','今井','川中島','安茂里','長野'];
const special=['東京','神田','御茶ノ水','四ツ谷','新宿','中野','三鷹','国分寺','立川'];
export const STOP_PATTERNS={
 '湘南新宿快速':['大宮','浦和','赤羽','池袋','新宿','渋谷','恵比寿','大崎','武蔵小杉','横浜'],
 '中央特快':special,
 '通勤特快':['東京','神田','御茶ノ水','四ツ谷','新宿','国分寺','立川','八王子','高尾'],
 '通勤快速':[...special,'荻窪','吉祥寺'],
 'ホリデー快速':['新宿','中野','三鷹','国分寺','立川','西立川','拝島','福生','青梅'],
 'おうめ':['東京','新宿','立川','拝島','河辺','青梅'],
 'はちおうじ':['東京','新宿','立川','八王子'],
 'はくば':['松本','豊科','穂高','信濃大町','白馬'],
 '信州':['塩尻','松本','田沢','明科','長野'],
 '大糸特急':['新宿','立川','八王子','大月','塩山','山梨市','石和温泉','甲府','韮崎','小淵沢','富士見','茅野','上諏訪','下諏訪','岡谷','塩尻','松本','豊科','穂高','信濃松川','信濃大町','白馬','南小谷'],
 '大糸快速':['南小谷','信濃森上','白馬','神城','簗場','信濃木崎','信濃大町'],
 'しなの':['京都','新大阪','大阪','塩尻','松本','穂高','信濃大町','神城','白馬'],
 '長野松本快速':['長野','川中島','篠ノ井','稲荷山','聖高原','坂北','西条','明科','田沢','松本'],
 'みすず':['松本','南松本','平田','村井','広丘','塩尻','みどり湖','岡谷'],
 'ナイトエクスプレス信州':['新宿','立川','八王子','松本','長野'],
 // 東海道線(東京〜米原〜京都)。停車駅は2025年時点の主な停車駅。
 '踊り子':['東京','品川','川崎','横浜','大船','藤沢','茅ヶ崎','平塚','小田原','湯河原','熱海'],
 '東海新快速':['豊橋','蒲郡','岡崎','安城','刈谷','大府','金山','名古屋','尾張一宮','岐阜','西岐阜','穂積','大垣'],
 'しらさぎ':['名古屋','尾張一宮','岐阜','大垣','米原'],
 'ホームライナー':['沼津','富士','清水','静岡','藤枝','島田','菊川','掛川','袋井','磐田','浜松'],
 '琵琶湖線新快速':['米原','彦根','南彦根','能登川','近江八幡','野洲','守山','草津','南草津','石山','大津','山科','京都','高槻','新大阪','大阪'],
 // 小田急: 準急・快速急行の停車駅(2022年3月改正以降)。
 '小田急準急':['代々木上原','下北沢','経堂','千歳船橋','祖師ヶ谷大蔵','成城学園前','狛江','登戸','向ヶ丘遊園'],
 '小田急千代田線直通急行':['代々木上原','下北沢','経堂','成城学園前','登戸','向ヶ丘遊園'],
 '小田急快速急行':['新宿','代々木上原','下北沢','登戸','新百合ヶ丘','町田','相模大野','海老名','本厚木','愛甲石田','伊勢原','鶴巻温泉','東海大学前','秦野','渋沢','新松田','開成','小田原'],
 '小田急快速急行江ノ島':['新宿','代々木上原','下北沢','登戸','新百合ヶ丘','町田','相模大野','中央林間','大和','湘南台','藤沢'],
 // 名鉄犬山線(現行ダイヤの停車駅を参考)。
 '名鉄犬山線特急':['名鉄名古屋','上小田井','岩倉','江南','犬山','犬山遊園','新鵜沼'],
 '名鉄犬山線急行':['名鉄名古屋','栄生','上小田井','西春','岩倉','布袋','江南','柏森','扶桑','犬山','犬山遊園','新鵜沼'],
 '名鉄犬山線ミュースカイ':['名鉄名古屋','岩倉','江南','犬山','犬山遊園','新鵜沼'],
 '名鉄常滑線ミュースカイ':['名鉄名古屋','金山','神宮前','中部国際空港'],
 '名鉄常滑線特急':['名鉄名古屋','金山','神宮前','太田川','尾張横須賀','朝倉','新舞子','常滑','中部国際空港'],
 '名鉄常滑線急行':['名鉄名古屋','金山','神宮前','大江','太田川','尾張横須賀','寺本','朝倉','古見','新舞子','大野町','常滑'],
 '名鉄津島線急行':['名鉄名古屋','栄生','須ヶ口','甚目寺','木田','勝幡','津島'],
 // 飯田線。伊那路は Wikipedia「伊那路 (列車)」、みすずは「飯田線」駅一覧の快速みすず欄(▼長野行のみ・▲飯田行のみ停車)。
 // 辰野から先(辰野支線・中央本線・篠ノ井線)は各駅に停車する(Wikipedia「みすず (列車)」)。
 '伊那路':['豊橋','豊川','新城','本長篠','湯谷温泉','中部天竜','水窪','平岡','温田','天竜峡','飯田'],
 'みすず長野行':['飯田','元善光寺','市田','伊那大島','上片桐','七久保','飯島','伊那福岡','小町屋','駒ケ根','大田切','宮田','赤木','沢渡','下島','伊那市','伊那北','田畑','北殿','木ノ下','伊那松島','沢','羽場','伊那新町','宮木','辰野',...MISUZU_EAST],
 'みすず飯田行':[...MISUZU_EAST,'辰野','宮木','羽場','沢','伊那松島','木ノ下','北殿','伊那北','伊那市','沢渡','宮田','駒ケ根','小町屋','伊那福岡','飯島','伊那本郷','七久保','上片桐','伊那大島','市田','元善光寺','伊那上郷','桜町','飯田'],
 '長野快速':['上諏訪','下諏訪','岡谷','みどり湖','塩尻','広丘','村井','平田','南松本','松本','田沢','明科','西条','坂北','聖高原','冠着','姨捨','稲荷山','篠ノ井','今井','川中島','安茂里','長野']
};
import {TOBU_SCENARIOS} from './tobu-services.js?v=179';
const base={
 yamanote:[item('yamanote','e235','普通')],
 chuo:[
 item('chuo-extended','e353','特急','東京','松本'),item('chuo-extended','211','普通','高尾','松本'),item('shinonoi-extended','383','特急','長野','塩尻'),item('shinonoi-extended','211','普通','長野','塩尻'),
 item('chuo','e233','快速','東京','高尾'),item('chuo','e233','通勤特快','東京','高尾',{pattern:'通勤特快'}),item('chuo','e233','中央特快','東京','高尾',{pattern:'中央特快',beyond:'立川'}),item('chuo','e233','快速（土休日）','東京','高尾',{pattern:'holiday'}),
 item('chuo-ome','e233','青梅特快','東京','青梅',{pattern:'中央特快',beyond:'立川'}),item('chuo','e233','通勤快速','東京','高尾',{pattern:'通勤快速',beyond:'立川'}),item('chuo-ome','e233','ホリデー快速','新宿','青梅',{pattern:'ホリデー快速'}),item('chuo-extended','e233','快速','東京','大月',{pattern:'all'}),
 item('chuo','e353','特急','東京','八王子'),item('chuo-ome','e353','特急おうめ','東京','青梅',{pattern:'おうめ'}),item('itsukaichi','e233','各駅停車','拝島','武蔵五日市',{pattern:'all',carCount:6}),item('chuo-itsukaichi','e233','各駅停車','立川','武蔵五日市',{pattern:'all',carCount:6}),item('ome-okutama','e233','各駅停車','青梅','奥多摩',{pattern:'all',carCount:4}),
 item('chuo-kofu','e353','特急'),item('chuo-kofu','211','普通'),item('chuo-shinshu','e353','特急'),item('chuo-shinshu','211','普通'),item('shinonoi','383','特急'),
 item('tatsuno','211','普通','岡谷','塩尻',{pattern:'all',startTime:'10:00:00'}),item('tatsuno-nagano','211','普通みすず','辰野','長野',{pattern:'all'}),item('shinonoi-extended','211','快速','長野','松本',{pattern:'長野松本快速'}),
 item('suwa-nagano','211','快速','上諏訪','長野',{pattern:'長野快速'}),item('chuo-extended','211','快速みすず','松本','岡谷',{pattern:'みすず'}),
 item('oito','e127','普通','南小谷','信濃大町'),item('oito','211','普通','信濃大町','松本'),item('oito','e127','快速','南小谷','信濃大町',{pattern:'大糸快速',night:true,startTime:'21:23:30'}),
 item('chuo-oito','e353','特急あずさ','新宿','南小谷',{pattern:'大糸特急'}),item('chuo-oito','e353','特急あずさ','松本','白馬',{pattern:'大糸特急'}),item('chuo-oito','383','特急しなの','塩尻','白馬',{pattern:'しなの',carCount:4})],
 osaka:[item('osaka','323','普通'),item('osaka','223','関空・紀州路快速'),item('osaka','221','大和路快速')],
 tokaido:[item('tokaido','207','普通'),item('tokaido','223-1000','新快速'),item('tokaido','681','特急'),item('tokaido','221','快速'),item('tokaido','221','普通'),item('tokaido','383','特急しなの','京都','大阪',{pattern:'しなの',night:true,startTime:'18:49:30'})],
 yamagata:[item('yamagata','719-5000','普通（赤岩廃止後）','福島','米沢',{era:'closed',startTime:'08:07:30'}),...([['米沢','新庄'],['米沢','山形'],['山形','新庄']].map(([from,to])=>item('yamagata','719-5000','普通（赤岩廃止後）',from,to,{era:'closed',startTime:'10:00:00'}))),item('yamagata','719-5000','普通（赤岩停車・休止前）','福島','米沢',{era:'active',startTime:'08:07:30'}),item('yamagata','719-5000','普通（赤岩通過・休止中）','庭坂','板谷',{era:'suspended',startTime:'08:16:30'})],
 shonan:[],
 // 小田急(ロマンスカーは未収録)。時刻は実際のダイヤの始発時刻を参考にし、駅間は区間別の計画速度で作る。
 odakyu:[
  item('odakyu','oer1000','各駅停車','新宿','本厚木',{pattern:'all',carCount:10,startTime:'12:26:00'}),
  item('odakyu','oer1000','各駅停車','本厚木','小田原',{pattern:'all',carCount:6,startTime:'11:02:00'}),
  item('odakyu-enoshima','oer1000','各駅停車','相模大野','片瀬江ノ島',{pattern:'all',carCount:6,startTime:'10:14:00'}),
  item('odakyu-tama','oer3000-1','各駅停車（多摩線）','新百合ヶ丘','唐木田',{pattern:'all',carCount:10,startTime:'10:05:00'}),
  item('odakyu','oer4000','準急','代々木上原','本厚木',{pattern:'小田急準急',beyond:'向ヶ丘遊園',carCount:10,startTime:'15:10:00'}),
  item('odakyu-fujisawa','oer8000','快速急行','新宿','藤沢',{pattern:'小田急快速急行江ノ島',carCount:10,startTime:'09:30:00'}),
  item('odakyu-express','oer8000','快速急行','新宿','小田原',{pattern:'小田急快速急行',carCount:10,startTime:'10:31:00'}),
  item('odakyu','oer4000','急行（千代田線直通）','代々木上原','向ヶ丘遊園',{pattern:'小田急千代田線直通急行',carCount:10,startTime:'16:18:00'})
 ],
 tsurumi:[item('tsurumi','e131-1000','普通','鶴見','海芝浦',{pattern:'all',carCount:3})],
 'tokaido-east':[],'tokaido-central':[],'tokaido-through':[],
 // 飯田線 豊橋〜辰野(OSM から作成)。時刻は実際のダイヤを参考にした推定。313系・213系は2両、373系は3両。
 iida:[
  ...['313','213'].flatMap((v,i)=>[
   item('iida',v,'普通','豊橋','豊川',{pattern:'all',carCount:2,startTime:i?'13:18:00':'10:18:00'}),
   item('iida',v,'普通','豊川','豊橋',{pattern:'all',carCount:2,startTime:i?'13:50:00':'10:50:00'}),
   item('iida',v,'普通','豊橋','辰野',{pattern:'all',carCount:2,startTime:i?'09:12:00':'06:07:00'}),
   item('iida',v,'普通','辰野','豊橋',{pattern:'all',carCount:2,startTime:i?'12:01:00':'05:46:00'})
  ]),
  item('iida','373','特急伊那路','豊橋','飯田',{pattern:'伊那路',carCount:3,startTime:'09:03:00'}),
  item('iida','373','特急伊那路','飯田','豊橋',{pattern:'伊那路',carCount:3,startTime:'15:39:00'}),
  item('iida','373','普通','駒ケ根','天竜峡',{pattern:'all',carCount:3,startTime:'15:58:00'}),
  item('iida','373','普通','天竜峡','飯田',{pattern:'all',carCount:3,startTime:'11:58:00'}),
  // 快速みすず(211系・JR東日本): 飯田→辰野→岡谷(折り返し)→塩尻→松本→長野、松本→飯田。各1本。
  item('iida-nagano','211','快速みすず','飯田','長野',{pattern:'みすず長野行',carCount:3,startTime:'06:55:00'}),
  item('iida-nagano-up','211','快速みすず','松本','飯田',{pattern:'みすず飯田行',carCount:3,startTime:'17:40:00'})
 ],
 tohoku:[item('tohoku','701','普通')],yagan:[item('yagan','6050','普通')],toho:['toho','toho-village','toho-center'].flatMap(id=>['6050','211'].map(v=>item(id,v,'普通',undefined,undefined,{pattern:'all',startTime:'09:00:00'})))
};
// 東海道線 東京〜米原〜京都(OSMの方向別線形)。上りは上り線のルートを走る。
const pair=(down,up,vehicle,service,from,to,extra)=>[item(down,vehicle,service,from,to,extra),item(up,vehicle,service,to,from,extra)];
const TOKAIDO_ADDED={
 'tokaido-east':[
  ...pair('tokaido-east','tokaido-east-up','e233-3000','普通','東京','熱海',{pattern:'all',carCount:15,startTime:'09:02:00'}),
  ...pair('tokaido-east','tokaido-east-up','e233-3000','普通','東京','小田原',{pattern:'all',carCount:10,startTime:'13:20:00'}),
  ...pair('tokaido-east','tokaido-east-up','e233-3000','普通','横浜','熱海',{pattern:'all',carCount:15,startTime:'16:05:00'}),
  ...pair('tokaido-east','tokaido-east-up','e257-5000','特急踊り子','東京','熱海',{pattern:'踊り子',carCount:9,startTime:'10:00:00'})
 ],
 'tokaido-central':[
  ...pair('tokaido-central','tokaido-central-up','211-5000','普通','熱海','静岡',{pattern:'all',carCount:6,startTime:'09:30:00'}),
  ...pair('tokaido-central','tokaido-central-up','315','普通','静岡','浜松',{pattern:'all',carCount:4,startTime:'11:12:00'}),
  ...pair('tokaido-central','tokaido-central-up','211-5000','普通','浜松','豊橋',{pattern:'all',carCount:6,startTime:'14:03:00'}),
  ...pair('tokaido-central','tokaido-central-up','315','新快速','豊橋','大垣',{pattern:'東海新快速',carCount:8,startTime:'10:15:00'}),
  ...pair('tokaido-central','tokaido-central-up','315','普通','岡崎','名古屋',{pattern:'all',carCount:8,startTime:'08:20:00'}),
  ...pair('tokaido-central','tokaido-central-up','211-5000','普通','大垣','米原',{pattern:'all',carCount:4,startTime:'12:40:00'}),
  // 373系の定期普通(2025年12月時点。乗りものニュース 2025-12-03、Wikipedia「JR東海373系電車」2026-04-01現在)。
  // 熱海〜沼津と浜松〜豊橋はどちらも6両。上下で時刻が違うので pair は使わない。
  item('tokaido-central','373','普通','熱海','沼津',{pattern:'all',carCount:6,startTime:'08:47:00',trainNumber:'1425M'}),
  item('tokaido-central-up','373','普通','沼津','熱海',{pattern:'all',carCount:6,startTime:'07:47:00',trainNumber:'1428M'}),
  item('tokaido-central','373','普通','浜松','豊橋',{pattern:'all',carCount:6,startTime:'07:07:00',trainNumber:'923M'}),
  item('tokaido-central-up','373','普通','豊橋','浜松',{pattern:'all',carCount:6,startTime:'06:07:00',trainNumber:'922M'}),
  // ホームライナー浜松3号(平日のみ、沼津18:30発→浜松20:10着。乗りものニュース 2025-12-03)。停車駅は Wikipedia「東海道線 (静岡地区)」。
  // 両数は3両・6両のどちらもあり、この列車の両数は未確認のため6両にしている。上りの号数の時刻は確認できないので下りのみ。
  item('tokaido-central','373','ホームライナー浜松','沼津','浜松',{pattern:'ホームライナー',carCount:6,startTime:'18:30:00',trainNumber:'ホームライナー浜松3号'})
 ],
 'tokaido-through':[
  ...pair('tokaido-numazu','tokaido-numazu-up','e233-3000','普通','東京','沼津',{pattern:'all',carCount:10,startTime:'08:40:00'}),
  ...pair('tokaido-central','tokaido-central-up','681','特急しらさぎ','名古屋','米原',{pattern:'しらさぎ',carCount:9,startTime:'09:48:00'}),
  item('tokaido-maibara','223-1000','新快速','米原','大阪',{pattern:'琵琶湖線新快速',carCount:12,startTime:'10:31:00'})
 ]
};
const TOKAIDO_BIWAKO=[
 ...pair('tokaido-biwako','tokaido-biwako-up','223-1000','新快速','米原','京都',{pattern:'琵琶湖線新快速',carCount:12,startTime:'10:31:00'}),
 ...pair('tokaido-biwako','tokaido-biwako-up','221','普通','米原','京都',{pattern:'all',carCount:8,startTime:'11:04:00'})
];
// These numbers refer to the original catalog, before removal or display sorting.
const removedChuo=new Set([43,44,45,46,48,52,53,60]);
function reviseChuo(entries){
 const revised=entries.flatMap((entry,i)=>{
  const number=i+1,reverse=!!entry[3].reverse;
  if(removedChuo.has(number))return [];
  if(number===25||number===26)return [item('chuo','e353','特急はちおうじ','東京','八王子',{pattern:'はちおうじ',reverse})];
  if(number===39||number===40)return [item('shinonoi-extended','e353','特急信州','塩尻','長野',{pattern:'信州',reverse})];
  if(number===54)return [item('tatsuno-nagano','211','快速みすず','松本','辰野',{pattern:'all'})];
  if(number===63||number===64)return [item('chuo-oito','e353','特急はくば','松本','白馬',{pattern:'はくば',reverse})];
  return [entry];
 });
 // Stable order retains the identities/progress of every unchanged service.
 return [...revised.filter(x=>x[1]==='e233'),...revised.filter(x=>x[1]!=='e233'),...([3,6].flatMap(carCount=>[false,true].map(reverse=>item('chuo-extended','e131','普通','高尾','松本',{pattern:'all',reverse,carCount})))),
  // Added after the existing entries so earlier service numbers and progress keep their identity.
  ...[3,6].flatMap(carCount=>[false,true].map(reverse=>item('shinonoi-extended','e131','普通','長野','松本',{pattern:'all',reverse,carCount}))),
  item('chuo-nagano','e257-5000','ナイトエクスプレス信州','新宿','長野',{pattern:'ナイトエクスプレス信州',night:true,carCount:9})];
}
export const serviceChoices=Object.fromEntries(Object.entries(base).map(([line,entries])=>{
 if(TOKAIDO_ADDED[line])return [line,TOKAIDO_ADDED[line]];
 if(line==='iida')return [line,entries];
 if(line==='shonan')return [line,[
  item('shonan','e233-3000','普通','大宮','横浜',{pattern:'all',carCount:15,startTime:'08:00:00'}),
  item('shonan-north','e233-3000','普通','横浜','大宮',{pattern:'all',carCount:15,startTime:'08:00:00'}),
  item('shonan','e233-3000','快速','大宮','横浜',{pattern:'湘南新宿快速',carCount:15,startTime:'09:00:00'}),
  item('shonan-north','e233-3000','快速','横浜','大宮',{pattern:'湘南新宿快速',carCount:15,startTime:'09:00:00'})
 ]];
 if(line==='tsurumi'){
  const [umi]=entries;
  return [line,[umi,[...umi.slice(0,3),{...umi[3],reverse:true}],
   item('tsurumi-ogimachi','e131-1000','普通','鶴見','扇町',{pattern:'all',carCount:3}),
   item('tsurumi-ogimachi-up','e131-1000','普通','扇町','鶴見',{pattern:'all',carCount:3}),
   item('tsurumi-okawa','e131-1000','普通','鶴見','大川',{pattern:'all',carCount:3}),
   item('tsurumi-okawa-up','e131-1000','普通','大川','鶴見',{pattern:'all',carCount:3})
  ]];
 }
 if(line==='yagan')return [line,TOBU_SCENARIOS.map(s=>s.preserveExistingSchedule?[s.routeId,s.vehicle,s.service,s.number===16?{reverse:true}:{}]:[s.routeId,s.vehicle,s.service,{from:s.start,to:s.end,pattern:'all',carCount:s.carCount,tobuScenario:s.id}])];
 const paired=entries.flatMap(entry=>[entry,[...entry.slice(0,3),{...entry[3],reverse:true,...(line==='tokaido'&&entry[1]==='383'?{night:false,startTime:'08:57:30'}:{})}]]);
 if(line==='tokaido')return [line,[...paired,...TOKAIDO_BIWAKO]];
 return [line,line==='chuo'?reviseChuo(paired):paired];
}));
export function buildConnectingRoutes(routes){
 const chuo=routes.get('chuo-extended'),oito=routes.get('oito'),shinonoi=routes.get('shinonoi-extended'),ome=routes.get('ome');
 const result=new Map([
 ...(routes.has('tatsuno')?[['tatsuno-nagano',joinRoutes([reverseRoute(sliceRoute(routes.get('tatsuno'),'岡谷','辰野'),{switchTrack:false}),sliceRoute(chuo,'岡谷','松本'),reverseRoute(sliceRoute(shinonoi,'長野','松本'),{switchTrack:false})],'tatsuno-nagano','辰野支線・中央線・篠ノ井線')]]:[]),
 ...(routes.has('odakyu-express')&&routes.has('odakyu-enoshima')?[['odakyu-fujisawa',{...orientRoute(joinRoutes([sliceRoute(routes.get('odakyu-express'),'新宿','相模大野'),sliceRoute(routes.get('odakyu-enoshima'),'相模大野','藤沢')],'odakyu-fujisawa','小田急小田原線・江ノ島線'),-2.12),line:'odakyu',serviceSpeedKmh:110}]]:[]),
 ['chuo-itsukaichi',joinRoutes([sliceRoute(ome,'立川','拝島'),routes.get('itsukaichi')],'chuo-itsukaichi','青梅線・五日市線')],
 ['chuo-ome',joinRoutes([sliceRoute(chuo,'東京','立川'),ome],'chuo-ome','中央線・青梅線')],
 ['chuo-oito',joinRoutes([chuo,reverseRoute(oito,{switchTrack:false})],'chuo-oito','中央線・大糸線')],
 ['chuo-nagano',joinRoutes([sliceRoute(chuo,'新宿','松本'),reverseRoute(sliceRoute(shinonoi,'長野','松本'),{switchTrack:false})],'chuo-nagano','中央線・篠ノ井線')],
 ...tokaidoThrough(routes),
 ['suwa-nagano',joinRoutes([sliceRoute(chuo,'上諏訪','松本'),reverseRoute(sliceRoute(shinonoi,'長野','松本'),{switchTrack:false})],'suwa-nagano','中央線・篠ノ井線・信越本線')]
 ]);
 if(routes.has('iida')&&result.has('tatsuno-nagano')){
  const iida=routes.get('iida'),through=result.get('tatsuno-nagano');
  result.set('iida-nagano',iidaThrough([iidaPart(iida,'飯田','辰野'),through],'iida-nagano',through));
  result.set('iida-nagano-up',iidaThrough([sliceRoute(through,'松本','辰野'),iidaPart(iida,'辰野','飯田')],'iida-nagano-up',through));
 }
 return result;
}

// 快速みすず: 飯田線(OSM)と辰野支線・中央本線・篠ノ井線の既存直通路線(辰野→岡谷→松本→長野)をつなぐ。
// 飯田線側は走る向きで駅の配線(ホーム・ドア側)を組み立ててから接続するので、上下で別の路線にする。
function iidaPart(iida,from,to){
 const sliced=sliceRoute(iida,from,to),prepared=sliced.meitetsuLayoutKey?sliced:prepareMeitetsuBranch(sliced);
 const {meitetsuBranch,meitetsuLayoutKey,meitetsuStationAudit,leftTrafficVersion,trafficSide,corridorSceneryPrepared,sceneryRegion,sceneryZones,drivingTrack,proceduralBuildings,serviceSpeedKmh,elevatedTrack,reverseDirection,...part}=prepared;
 return part;
}
function iidaThrough(parts,id,through){
 const route=joinRoutes(parts,id,'飯田線・中央本線・篠ノ井線');
 // 接続駅(辰野)は後ろの区間の駅で置き換わるので、ドア側が無ければ飯田線側の値を使う。
 const sides=new Map(parts.flatMap(p=>p.stations.filter(st=>st.doorSide).map(st=>[st.name,st.doorSide])));
 const fill=st=>st.doorSide||!sides.has(st.name)?st:{...st,doorSide:sides.get(st.name)};
 route.stations=route.stations.map(fill);route.sceneryStations=route.stations;
 // 先頭区間の向きの印(leftTrafficVersion・reverseDirection)は全体には当てはまらないので外す。
 return {...route,leftTrafficVersion:undefined,reverseDirection:undefined,line:'iida',company:'直通',serviceSpeedKmh:through.serviceSpeedKmh,
  geometryQuality:'飯田〜辰野はOSMから作成した飯田線、辰野から先は辰野支線(岡谷で折り返し)・中央本線・篠ノ井線の既存線形を接続。'};
}

// Through services that cross a company boundary on the Tokaido Line.
function tokaidoThrough(routes){
 const east=routes.get('tokaido-east'),eastUp=routes.get('tokaido-east-up'),central=routes.get('tokaido-central'),centralUp=routes.get('tokaido-central-up'),biwako=routes.get('tokaido-biwako'),west=routes.get('tokaido');
 const out=[];
 // joinRoutes は drivingTrack を捨てるので、両区間と同じく自線の中心(0m)を通しで与える。
 const tag=(route,name)=>({...route,drivingTrack:[[-300,0],[route.length+300,0]],line:'tokaido',company:'直通',leftTrafficVersion:5,proceduralBuildings:true,serviceSpeedKmh:110,geometryQuality:name});
 if(east&&central)out.push(['tokaido-numazu',tag(joinRoutes([east,sliceRoute(central,'熱海','沼津')],'tokaido-numazu','東海道線'),'東京〜熱海はJR東日本区間、熱海〜沼津はJR東海区間のOSM線形を熱海で接続。')]);
 if(eastUp&&centralUp)out.push(['tokaido-numazu-up',tag(joinRoutes([sliceRoute(centralUp,'沼津','熱海'),eastUp],'tokaido-numazu-up','東海道線'),'沼津〜熱海はJR東海区間、熱海〜東京はJR東日本区間のOSM線形を熱海で接続。')]);
 if(biwako&&west)out.push(['tokaido-maibara',throughKyoto(biwako,west)]);
 return out;
}
// 琵琶湖線(OSMの方向別線形)とJR京都線(4線の試作配線)を京都で接続する(下りのみ)。
// 京都駅は琵琶湖線側のホームを使い、京都を出てから外側線(新快速の線路、中心線から-8m)へ移る。
function throughKyoto(biwako,west){
 const sliced=selectTokaidoServiceTrack(sliceRoute(west,'京都','大阪'),'新快速');
 // JR京都線の座標は [s,x,z] だけなので、琵琶湖線の [s,x,z,高さ] にそろえる(高さ0=地平)。
 const outer={...sliced,points:sliced.points.map(p=>p.length>=4?p:[...p,0])};
 const route=joinRoutes([biwako,outer],'tokaido-maibara','東海道線'),boundary=biwako.length,L=route.length,player=-8;
 const kyoto=biwako.stations.at(-1);
 route.stationLayouts={...outer.stationLayouts,...biwako.stationLayouts,京都:biwako.stationLayouts?.京都};
 route.stations=route.stations.map(st=>{
  if(st.s<=boundary+1)return st.name==='京都'?{...st,doorSide:kyoto.doorSide}:st;
  const board=route.stationLayouts[st.name]?.platforms?.find(p=>p.boarding);
  if(!board)return st;
  const middle=(board.edges[0][1]+board.edges[0][2])/2;
  return {...st,doorSide:middle>player?'right':'left'};
 });
 route.sceneryStations=route.stations;
 const lanes=[0,8,16].map(x=>({knots:[[boundary+60,x],[L+300,x]],direction:x===0?'same':'opposing',mainCorridor:true,trafficMain:true,line:'JR京都線'}));
 const mapped=route.neighborTracks.filter(t=>t.mappedTrack&&t.knots[0][0]<boundary).map(t=>({...t,knots:t.knots.filter(([s])=>s<=boundary+60)})).filter(t=>t.knots.length>1);
 route.neighborTracks=[...mapped,...lanes];
 route.drivingTrack=[[-300,0],[boundary+60,0],[boundary+420,player],[L+300,player]];
 // 米原〜京都は複線、京都〜大阪は既存のJR京都線と同じ4線(外側線を走る)。
 route.trafficSections=[{sStart:-300,sEnd:boundary+60,tracks:2},{sStart:boundary+60,sEnd:L+300,tracks:4}];
 return {...route,leftTrafficVersion:5,line:'tokaido',company:'直通',proceduralBuildings:true,serviceSpeedKmh:120,corridorSceneryPrepared:true,
  geometryQuality:'米原〜京都はOSMの方向別線形、京都〜大阪は既存のJR京都線(4線の試作配線)。京都で接続。'};
}
