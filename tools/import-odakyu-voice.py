"""Cut the supplied Odakyu driver station-name recordings into one file per station.

素材: sounds/kanko0_oer1.mp3 (南新宿〜新百合ヶ丘), kanko0_oer2.mp3 (柿生〜),
kanko_oer_enoshima.mp3 (東林間〜片瀬江ノ島), kanko_oer_tama.mp3 (五月台〜唐木田)。
起点駅(新宿・相模大野・新百合ヶ丘)は収録されていない。

区切り位置の決め方(v147):
- 江ノ島線・多摩線は駅名の間に無音があり、無音検出の区切り数が駅数と一致。
- 小田原線の2本は駅名が続けて読まれるため、音量の谷を候補に、駅名の拍数に
  比例する長さで動的計画法により区切りを選んだ。
- Windows 標準の日本語音声認識(駅名だけの文法)で各断片を照合し、認識できた
  断片はすべて想定の駅名と一致した(経堂を「長後」と聞き違えた1件を除く)。
- kanko0_oer2.mp3 の本厚木より後ろは読み上げ順が地理順と異なり区切りを確定
  できなかったため使わない。該当駅(愛甲石田〜小田原)は駅名なしの「停車」喚呼。
- 話者は湘南新宿ラインと同じ dv1。新宿の駅名は湘南新宿ラインの
  se-wav/kanko_syo/dv1_sn_st04.wav を使う(station-voice-data.js)。
- 発車時は「戸閉、点(dv1_tojime1)。出発進行(dv1_signalBs)。〇〇発車(駅名+dv1_dept)」。
  3つの共通音声は他話者の 001/003/066 との MFCC-DTW 照合で最も近いものを選んだ。

usage: python tools/import-odakyu-voice.py <dengo_thef folder>
"""
import argparse
import json
import subprocess
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "dist/assets/final/driver-voice/odakyu"
CUTS = {
    "kanko0_oer1.mp3": [
        ("南新宿", 0.04, 1.30), ("参宮橋", 1.30, 2.38), ("代々木八幡", 2.38, 3.53), ("代々木上原", 3.53, 4.72),
        ("東北沢", 4.72, 5.92), ("下北沢", 5.92, 6.99), ("世田谷代田", 6.99, 8.20), ("梅ヶ丘", 8.20, 9.13),
        ("豪徳寺", 9.13, 10.05), ("経堂", 10.05, 10.78), ("千歳船橋", 10.78, 11.96), ("祖師ヶ谷大蔵", 11.96, 13.28),
        ("成城学園前", 13.28, 14.88), ("喜多見", 14.88, 15.40), ("狛江", 15.40, 16.03), ("和泉多摩川", 16.03, 17.21),
        ("登戸", 17.21, 17.77), ("向ヶ丘遊園", 17.77, 19.60), ("生田", 19.60, 20.26), ("読売ランド前", 20.26, 21.58),
        ("百合ヶ丘", 21.58, 22.56), ("新百合ヶ丘", 22.56, 23.81)],
    "kanko0_oer2.mp3": [
        ("柿生", 0.05, 0.76), ("鶴川", 0.76, 1.54), ("玉川学園前", 1.54, 3.01), ("町田", 3.01, 3.77),
        ("相模大野", 3.77, 4.81), ("小田急相模原", 4.81, 6.27), ("相武台前", 6.27, 7.42), ("座間", 7.42, 8.06),
        ("海老名", 8.06, 8.71), ("厚木", 8.71, 9.44), ("本厚木", 9.44, 10.30)],
    "kanko_oer_enoshima.mp3": [
        ("東林間", 0.00, 1.25), ("中央林間", 1.53, 2.76), ("南林間", 3.05, 4.20), ("鶴間", 4.52, 5.18),
        ("大和", 5.41, 6.20), ("桜ヶ丘", 6.38, 7.49), ("高座渋谷", 7.81, 8.83), ("長後", 9.10, 9.80),
        ("湘南台", 10.02, 10.94), ("六会日大前", 11.20, 12.81), ("善行", 13.06, 13.91), ("藤沢本町", 14.11, 15.43),
        ("藤沢", 15.69, 16.53), ("本鵠沼", 16.69, 17.70), ("鵠沼海岸", 17.89, 19.10), ("片瀬江ノ島", 19.34, 20.54)],
    "kanko_oer_tama.mp3": [
        ("五月台", 0.00, 0.87), ("栗平", 1.13, 1.89), ("黒川", 2.04, 2.82), ("はるひ野", 2.97, 3.79),
        ("小田急永山", 4.14, 5.56), ("小田急多摩センター", 5.91, 7.57), ("唐木田", 7.77, 8.55)],
}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("source", type=Path)
    opts = parser.parse_args()
    OUT.mkdir(parents=True, exist_ok=True)
    mapping, index = {}, 0
    for name, rows in CUTS.items():
        for station, start, end in rows:
            file = f"{index:02d}.mp3"
            length = end - start
            subprocess.run(["ffmpeg", "-v", "error", "-y", "-ss", f"{start:.3f}", "-t", f"{length:.3f}",
                            "-i", str(opts.source / "sounds" / name), "-ac", "1",
                            "-af", f"afade=t=in:d=0.015,afade=t=out:st={max(0, length - .03):.3f}:d=0.03",
                            "-codec:a", "libmp3lame", "-q:a", "4", str(OUT / file)], check=True)
            mapping[station] = "odakyu/" + file
            index += 1
    (OUT / "stations.json").write_text(json.dumps(mapping, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    print(len(mapping), "stations")


if __name__ == "__main__":
    main()
