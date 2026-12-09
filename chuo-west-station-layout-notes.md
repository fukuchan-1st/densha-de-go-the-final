# 中央西線の運転台と駅構造(v168)

## 運転台パネル(315系・211系5000番台)

### 原因
- 2両とも、BVE の計器がほぼすべて JR東海用プラグインのパネル番号(`ats216` など)で動く。取り込み時の対応表が空(`mapping={}`)だったため、速度計・BC/MR 計・ノッチ表示・知らせ灯などが全部捨てられていた。315系は代わりに手描きの仮の速度針が重ねてあった。
- 211系5000番台は「計器盤の帯」だけを描くモード(`beginCabDashboard` の切り抜き)で表示されていたため、柱・ATS表示器・上の計器・時刻表差しなどが水平に切れていた。
- 315系は `viewOrigin` を手で y=240 に動かしていたため、景色の消失点がパネルの [This] Origin(1073, 911)とずれていた。

### 直したこと
- `tools/import-chuo-west-meitetsu-vehicles.py` にプラグイン番号の対応表を追加(`PANEL_315`、`PANEL_211_5000`)。
  - 315系: DigitalMeter.ini(ats216=速度×10、ats217〜219=速度の各桁、ats116/117=BC/MR)、DigitalNotch.ini(ats122/123=力行/制動ノッチ)、ats19=知らせ灯、ats2/ats6=P電源/ATS-P、ats135=マスコンキー。
  - 211系5000番台: RealAnalogGauge の SpeedoMeter.csv(ats240 の角度表)、ats115/118=BC/MR、ats120=制動ノッチ、ats121=架線電圧、ats19=知らせ灯、ats2/ats6。
  - ats216 の目盛り(0〜1600)は 0〜160 km/h に戻す。速度の百・十の位は BVE と同じく先頭の 0 を表示しない(`blankLeading`)。
- `python tools/fix-chuo-west-panels.py <dengo_thef>` で、この2両だけを取り込み直せる(名鉄車両・時報素材は触らない)。
- `dist/final-panel.js`: 211系5000番台を一枚絵の運転台(`fullImage`)にし、315系の手描き針と消失点の手動指定を削除。消失点は両車とも BVE の Origin から計算する。
- ブレーキ表示のコマ順(0=なし、1=抑速、2〜8=B1〜B7、9=非常)が本作の制動段と一致することを確認。

## 駅構造(名古屋〜多治見)

`dist/chuo-west-station-layouts.js` の `CHUO_WEST_SECTIONS` に、下り(名古屋→多治見)の運転士から見た左→右の並びを書いた。線路は提供 BVE の線形にすでにあるので、並びを駅位置の実際の線路へ順番どおりに当てはめ(動的計画法)、ホームだけを置く。逆方向(しなの号の塩尻→名古屋)は左右を反転して同じ表を使う。`doorSide` は自列車の線路に接するホームの側から決める(両側にホームがある線は元シナリオのドア側を優先)。

| 駅 | 構造 | 並び |
|---|---|---|
| 名古屋 | 中央線7〜10番線+東海道線 | 線路間隔 7〜16 m の所を島式ホームとする |
| 金山 | 島式1面2線 | D P U |
| 鶴舞 | 相対式2面2線 | P D U P |
| 千種 | 島式1面2線 | D P U |
| 大曽根 | 島式1面2線+外側の待避線 | d D P U u |
| 新守山 | 島式2面4線 | d P D u P U |
| 勝川 | 2面2線(島式の設計で中央2線未敷設) | D P:9 s s P:9 U |
| 春日井 | 単式+島式(3番線撤去)、中線 | P D s U P:8 |
| 神領 | 単式+島式 | s P D U P |
| 高蔵寺 | 3面5線(愛知環状鉄道を含む) | D P s P s U P:8 s |
| 定光寺 | 相対式2面2線 | P D U P |
| 古虎渓 | 相対式2面2線 | P D U P |
| 多治見 | 単式+島式2面(5番線=太多線) | s P s D P s s U P |

全 21 シナリオ(中央西線 18 本+しなの 3 本)で、置いたホームの側と BVE シナリオのドア側がすべて一致することをテストで確認している(`tests/chuo-west-v168.test.mjs`)。

### 参考にしたページ(2026年12月閲覧、日本語版ウィキペディア各駅記事の「駅構造」節)
- 名古屋 https://ja.wikipedia.org/wiki/名古屋駅
- 金山 https://ja.wikipedia.org/wiki/金山駅_(愛知県)
- 鶴舞 https://ja.wikipedia.org/wiki/鶴舞駅
- 千種 https://ja.wikipedia.org/wiki/千種駅
- 大曽根 https://ja.wikipedia.org/wiki/大曽根駅
- 新守山 https://ja.wikipedia.org/wiki/新守山駅
- 勝川 https://ja.wikipedia.org/wiki/勝川駅
- 春日井 https://ja.wikipedia.org/wiki/春日井駅_(JR東海)
- 神領 https://ja.wikipedia.org/wiki/神領駅
- 高蔵寺 https://ja.wikipedia.org/wiki/高蔵寺駅
- 定光寺 https://ja.wikipedia.org/wiki/定光寺駅
- 古虎渓 https://ja.wikipedia.org/wiki/古虎渓駅
- 多治見 https://ja.wikipedia.org/wiki/多治見駅

### 近似・対象外
- ホーム幅(端のホーム 4.5 m)、ホーム長(220 m、定光寺・古虎渓は 170 m)は推定。
- 名古屋は中央線以外の番線まで含めて線路間隔から島式ホームを置いており、番線ごとの厳密な形ではない。
- 多治見より先(土岐市〜中津川〜塩尻)は対象外。延長シナリオ(多治見→中津川・塩尻)は塩尻発の線形を反転して使っているため、自列車が上り線の位置を走る既存の問題があり、今回は触っていない。
- JR東海の駅構内図ページは取得していない(高蔵寺・神領・新守山の番線の向きはウィキペディアの記述と BVE の線路配置で判断)。
