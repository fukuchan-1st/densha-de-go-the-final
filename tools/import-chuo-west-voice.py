"""中央西線の運転士喚呼(dv2 話者)を取り込む。

素材:
- 駅名: 「瀬戸大橋線運転士-2026-12-10-00-32-塩尻-せば-…」.mp3(31秒、塩尻→名古屋の40駅を続けて読み上げ)
- 共通喚呼: se_wav/kanko/kanko_com1(dv2 の停車・戸閉・発車・信号・制限・停止位置)
- 時刻喚呼: se_wav/kanko/kanko_time1(dv2 の定通・早着・秒・分)

区切り位置の決め方: 駅名の間に 0.1 秒前後の小さな音量の谷しかないため、-30dB 未満が 60ms 以上続く
谷を候補(45個の断片)とし、駅名の拍数に比例する長さ(0.20 + 0.11 × 拍数 秒)で動的計画法により
40駅へ割り当てた。全駅の長さが予測と ±0.12 秒以内に収まる(上松・木曽福島・南木曽・田立・坂下は
語中の谷をまたいで1駅とした)。

usage: python tools/import-chuo-west-voice.py <駅名mp3> <se_wav フォルダー>
"""
import argparse
import json
import shutil
import subprocess
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
VOICE = ROOT / "dist/assets/final/driver-voice"
CUTS = [
    ("塩尻", 0.00, 0.74), ("洗馬", 0.82, 1.26), ("日出塩", 1.38, 2.03), ("贄川", 2.14, 2.81),
    ("木曽平沢", 2.95, 3.77), ("奈良井", 3.86, 4.36), ("藪原", 4.45, 5.09), ("宮ノ越", 5.19, 6.05),
    ("原野", 6.15, 6.58), ("木曽福島", 6.71, 7.55), ("上松", 7.66, 8.32), ("倉本", 8.51, 9.14),
    ("須原", 9.26, 9.79), ("大桑", 9.90, 10.51), ("野尻", 10.60, 11.13), ("十二兼", 11.23, 12.04),
    ("南木曽", 12.13, 12.75), ("田立", 12.88, 13.42), ("坂下", 13.60, 14.27), ("落合川", 14.39, 15.26),
    ("中津川", 15.35, 16.18), ("美乃坂本", 16.29, 17.22), ("恵那", 17.33, 17.67), ("武並", 17.77, 18.38),
    ("釜戸", 18.49, 19.01), ("瑞浪", 19.09, 19.78), ("土岐市", 19.88, 20.42), ("多治見", 20.54, 21.03),
    ("古虎渓", 21.14, 21.82), ("定光寺", 22.28, 23.15), ("高蔵寺", 23.26, 24.01), ("神領", 24.10, 24.82),
    ("春日井", 24.97, 25.54), ("勝川", 25.67, 26.27), ("新守山", 26.39, 27.29), ("大曽根", 27.40, 28.01),
    ("千種", 28.13, 28.63), ("鶴舞", 28.78, 29.33), ("金山", 29.45, 30.06), ("名古屋", 30.14, 30.68),
]


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("names", type=Path)
    parser.add_argument("se_wav", type=Path)
    opts = parser.parse_args()
    out = VOICE / "chuo-west"
    out.mkdir(parents=True, exist_ok=True)
    mapping = {}
    for index, (station, start, end) in enumerate(CUTS):
        # 前後に少し余白を足す(隣の駅名に食い込まない範囲で)。
        before = CUTS[index - 1][2] if index else 0.0
        after = CUTS[index + 1][1] if index + 1 < len(CUTS) else end + 0.3
        start, end = max(before, start - 0.04), min(after, end + 0.06)
        length = end - start
        file = f"{index:02d}.mp3"
        subprocess.run(["ffmpeg", "-v", "error", "-y", "-ss", f"{start:.3f}", "-t", f"{length:.3f}",
                        "-i", str(opts.names), "-ac", "1",
                        "-af", f"afade=t=in:d=0.015,afade=t=out:st={max(0, length - .03):.3f}:d=0.03",
                        "-codec:a", "libmp3lame", "-q:a", "4", str(out / file)], check=True)
        mapping[station] = "chuo-west/" + file
    (out / "stations.json").write_text(json.dumps(mapping, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    for folder in ("kanko_com1", "kanko_time1"):
        shutil.copytree(opts.se_wav / "kanko" / folder, VOICE / "se-wav" / folder, dirs_exist_ok=True)
    print(len(mapping), "stations")


if __name__ == "__main__":
    main()
