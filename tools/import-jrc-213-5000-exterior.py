"""213系5000番台(JR東海)の外観を RTM パック(dengo_thef/structures/assets の 6R_213-5000)から取り込む。

211系5000番台と同じ作者のパックなので、import-rtm-exteriors.py の "211" 用の処理
(ドア・表示幕・前照灯の切り替え)を使う。2両編成: クモハ213(Mc_1)+クハ212(Tc_1)。
出力はローカル専用の dist/assets/opposing/local-rtm/ に 213-*.gz として置き、manifest の "213" にする。

使い方: python tools/import-jrc-213-5000-exterior.py <dengo_thef>/structures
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


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("pack", type=Path)
    pack = parser.parse_args().pack
    read = lru_cache(None)(lambda name: (pack / name).read_bytes())
    paths = {"head": f"{rtm.RESOURCE}json/ModelTrain_6R_Mc213-5000_1.json",
             "tail": f"{rtm.RESOURCE}json/ModelTrain_6R_Tc213-5000_1.json"}
    final = rtm.OUTPUT
    with tempfile.TemporaryDirectory() as tmp:
        rtm.OUTPUT = Path(tmp)
        model = rtm.linked_formation("211", read, paths, [["head", "tail"]], {"tail"}, strict_doors=False)  # 2 doors a side
        rtm.OUTPUT = final
        for image in Path(tmp).glob("*.webp"):
            shutil.copyfile(image, final / image.name)
        for role, item in model["variants"].items():
            for key in ("file", "indexFile"):
                src = Path(tmp) / Path(item[key]).name
                dst = "213-" + src.name[len("211-"):]
                shutil.copyfile(src, final / dst)
                item[key] = f"local-rtm/{dst}"
    model["formations"] = {"2": ["head", "tail"], "4": ["head", "tail", "head", "tail"]}
    model["carCount"] = 2
    rtm.save_models({"213": model})
    print("213", sorted(model["variants"]))


if __name__ == "__main__":
    main()
