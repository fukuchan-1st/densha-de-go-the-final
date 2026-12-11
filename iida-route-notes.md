# 飯田線 豊橋〜辰野・213系・路線メニューのまとめカード(v177)

## 素材
- dengo_thef に飯田線の BVE 路線データはない(`data/KOJIKATO/JR-C/JR-C_ChuoLine/iida_hosenku1` は2駅の試験用マップ、
  `kuusemi/Chuo West Line/Structures/iida_hosenku` は木・草の部品だけ)。名鉄の支線と同じく公開データから作った。
- 213系: `train/JRW213`(JR西日本の213系パック)。運転台・音・パラメータはこのパック、性能曲線は Vehicle_txt が参照する
  shallowf 211系の notch.txt(参照先が dengo_thef の外を指すので `data/ooito/shallowf/211/notch` に読み替え)。
  Vehicle_txt が指す `File_RTc.txt` はなく、`File_RTc-0.txt` を使う。ats88=速度計(RealAnalogGauge の Speedometer.csv)、ats48=架線電圧。
  `python tools/import-added-trains.py <dengo_thef> --ids 213`
- 213系5000番台の外観: `structures/assets`(6R の RTM、クモハ213+クハ212)。`tools/import-jrc-213-5000-exterior.py` で
  ローカル専用の `dist/assets/opposing/local-rtm/`(git 管理外)へ。公開版の対向列車は211系で代用。

## 路線(`python tools/import-iida-osm.py`、キャッシュは tools/cache/iida)
- 線形・停止位置: OSM の route=railway リレーション 1868056(ODbL)。リレーションに停止位置がない
  小坂井・豊川・長篠城・大嵐・伊那本郷 は、前後の駅の間の線路で駅の点に最も近い点に置いた。
- 高低: 国土地理院 DEM(z14)。800 m で平滑化、±25‰ に抑える。トンネル内は両坑口の地面を直線で結ぶ(山の上を走らない)。
  豊橋 0 m → 辰野 約716 m(実際の標高差 約718 m)。
- 単線・複線と行き違い駅: ja.wikipedia「飯田線」駅一覧の線路欄(|| 複線 豊橋〜豊川、◇ 行き違い可能、｜ 交換不可)。
- 駅の配線: OSM の線路・ホームの並びから推定し、行き違い駅で2線目が読めない駅は相対式2面2線と仮定。
  行き違い駅は下り(豊橋→辰野)が左側の線、上りは右側の線を走る(meitetsu-branch-layouts.js の仕組み。
  単線区間では反対向きの線は駅の中だけで、`passingLoop` の印を付ける)。
- 速度制限: 曲線半径からの推定と最高 85 km/h。
- 景観: sceneryRegion 'iida'。豊橋〜豊川・鼎〜桜町・伊那市〜伊那北は市街、新城・駒ケ根・辰野は郊外、他は駅の近くが郊外・駅間は山。
- 駅名は JR の表記(駒ケ根)。

## シナリオ(メニュー「飯田線」、計14)
- 普通 豊橋〜豊川、豊川〜豊橋、豊橋〜辰野、辰野〜豊橋: 313系・213系 各2両。
- 特急伊那路 豊橋→飯田・飯田→豊橋: 373系3両。停車駅は Wikipedia「伊那路 (列車)」(豊橋・豊川・新城・本長篠・湯谷温泉・中部天竜・水窪・平岡・温田・天竜峡・飯田)。
- 普通 駒ケ根→天竜峡、天竜峡→飯田: 373系3両。
- 快速みすず 飯田→長野(`iida-nagano`)、松本→飯田(`iida-nagano-up`): 211系(JR東日本)3両。
  経路は Wikipedia「みすず (列車)」のとおり 辰野→川岸→岡谷(折り返し)→みどり湖→塩尻→松本→長野。
  既存の直通路線 tatsuno-nagano に飯田線の区間をつないだもの(service-catalog.js の iidaPart/iidaThrough)。
  飯田線内の停車駅は駅一覧の快速みすず欄(▼長野行のみ・▲飯田行のみ)、辰野から先は各駅。
- 時刻はすべて推定(記事に発時刻がないため)。両数も実際の運用と違うことがある。
- 運転士喚呼は JR東海区間と同じ dv2 の話者(駅名の録音はないので「停車」「〇両」だけ)。

## 路線メニューのまとめカード
- 路線選択の「中央線系統」(中央東線・篠ノ井線・大糸線/飯田線/中央西線・篠ノ井線・大糸線)と
  「東海道線」(JR東日本区間/JR東海区間/JR西日本区間/直通シナリオ)は1枚のカードにまとめ、押すと別メニュー(ダイアログ)で選ぶ。
  `final-app.js` の ROUTE_GROUPS。META(各路線)はそのままなので、進捗・購入の記録キーは変わらない。

## テスト
- 新規: `tests/iida-v177.test.mjs`(駅数・距離・勾配、全シナリオの組み立て、上下のドア側、停車駅、213系)。
- 期待値の更新: operating-schedules(208シナリオ/4898区間)、train-selection・tokaido-menu(飯田線が空でない)、
  service-expansion(飯田線の片道シナリオ)。
- 既知の失敗(今回と無関係): 車両数 30≠22、小田急の対向線路、湘南新宿ライン横浜のホーム幅。
