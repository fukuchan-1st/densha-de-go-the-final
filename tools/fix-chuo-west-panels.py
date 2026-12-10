"""指定した車両だけを取り込み直し、運転台計器(プラグイン番号)を対応づける。

使い方: python tools/fix-chuo-west-panels.py <dengo_thef> [--ids 315 211-5000 mei2000]
既定は中央西線の 315系・211系5000番台。名鉄2000系は --ids mei2000(train/mei2200 を使う)。
時報素材を使う名鉄1200系は対象外(全体の作り直しは import-chuo-west-meitetsu-vehicles.py)。
"""
import argparse
import importlib
import json
import shutil
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
tool = importlib.import_module("import-chuo-west-meitetsu-vehicles")
v = tool.v
TARGETS = ("315", "211-5000")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("source", type=Path)
    parser.add_argument("--ids", nargs="+", default=list(TARGETS))
    args = parser.parse_args()
    recipes_path, manifest_path = v.ASSETS / "vehicle-recipes.json", v.ASSETS / "vehicles/manifest.json"
    recipes, manifest = [json.loads(p.read_text(encoding="utf-8")) for p in (recipes_path, manifest_path)]
    for cfg in tool.CONFIG:
        if cfg["id"] not in args.ids or cfg["id"] == "mei1200":
            continue
        target = v.ASSETS / "vehicles" / cfg["id"]
        shutil.rmtree(target, ignore_errors=True)  # 番号が変わるので古い素材を残さない
        recipe, entries = v.import_one(args.source, cfg)
        tool.finish_panel(recipe)
        if cfg.get("packId"):
            recipe["packId"] = cfg["packId"]
        recipes["trains"] = [row if row["id"] != recipe["id"] else recipe for row in recipes["trains"]]
        manifest["trains"][recipe["id"]] = entries
        print(recipe["id"], len(recipe["panel"]["elements"]), "panel elements", len(entries), "assets")
    v.helpers.replace_json(recipes_path, recipes)
    v.helpers.replace_json(manifest_path, manifest)


if __name__ == "__main__":
    main()
