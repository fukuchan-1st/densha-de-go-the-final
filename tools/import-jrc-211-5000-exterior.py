"""211系5000番台(JR東海)の外観を RTM パック 6R_JRC211-5000 から取り込む。

長野の 211 系(6R_JRE211-nagano)と同じ作者・同じオブジェクト名なので、変換は
import-rtm-exteriors.py の "211" 用の処理(ドア・表示幕・前照灯の切り替え)をそのまま使う。
出力はローカル専用の dist/assets/opposing/local-rtm/ に 211-5000-*.gz として置き、
manifest の "211-5000"(以前は BVE の .x から作ったもの)を置き換える。

使い方: python tools/import-jrc-211-5000-exterior.py <dengo_thef>/structures/6R_JRC211-5000
"""
import argparse
import importlib.util
import shutil
import tempfile
from functools import lru_cache
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
spec = importlib.util.spec_from_file_location("rtm", ROOT / "tools/import-rtm-exteriors.py")
rtm = importlib.util.module_from_spec(spec)
spec.loader.exec_module(rtm)

# パックの車両番号: 1 クハ210(車いす) 2 サハ211 3 モハ210 4 クモハ211 5 クハ210 6 モハ210-5050 7 クモハ211
ROLES = {"head": 4, "motor": 3, "trailer": 2, "tail": 1, "motor3": 6, "tail3": 5}
THREE = ["head", "motor3", "tail3"]
FOUR = ["head", "motor", "trailer", "tail"]


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("pack", type=Path)
    pack = parser.parse_args().pack
    read = lru_cache(None)(lambda name: (pack / name).read_bytes())
    paths = {role: f"{rtm.RESOURCE}json/ModelTrain_6R_Tc211-5000_{n}.json" for role, n in ROLES.items()}
    final = rtm.OUTPUT
    with tempfile.TemporaryDirectory() as tmp:
        rtm.OUTPUT = Path(tmp)
        # "tail"/"tail6" の判定(尾灯側の点灯)を流用するため、3 両編成の後尾は tail6 の名前で変換する。
        renamed = {("tail6" if role == "tail3" else role): path for role, path in paths.items()}
        model = rtm.linked_formation("211", read, renamed,
                                     [["head", "motor3", "tail6"], FOUR], {"tail", "tail6"})
        rtm.OUTPUT = final
        for image in Path(tmp).glob("*.webp"):  # テクスチャはハッシュ名なので、そのまま置き場へ移す。
            shutil.copyfile(image, final / image.name)
        variants = {}
        for role, item in model["variants"].items():
            name = "tail3" if role == "tail6" else role
            for key in ("file", "indexFile"):
                src = Path(tmp) / Path(item[key]).name
                dst = f"211-5000-{name}" + src.name[len(f"211-{role}"):]
                shutil.copyfile(src, final / dst)
                item[key] = f"local-rtm/{dst}"
            variants[name] = item
    model["variants"] = variants
    model["roleRotations"] = {role: (3.141592653589793 if role in {"tail", "tail3"} else 0) for role in variants}
    model["formations"] = {"3": THREE, "4": FOUR, "6": THREE + THREE, "8": FOUR + FOUR}
    model["carCount"] = 4
    rtm.save_models({"211-5000": model})
    print("211-5000", sorted(variants))


if __name__ == "__main__":
    main()
