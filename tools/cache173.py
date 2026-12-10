"""v173: dist の ?v=1xx(100〜199)をすべて ?v=173 にそろえる。

名鉄犬山線・各務原線(OpenStreetMap + 国土地理院 DEM)と、駅構造・併用軌道の新しいモジュール
meitetsu-branch-layouts.js を追加し、route-traffic.js などが変わったため、
ブラウザーのキャッシュに古いモジュールが残らないよう一括で上げる。テストの import も同じ番号にそろえる。
"""
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
PATTERN = re.compile(r"\?v=1\d\d(?![0-9a-z])")


def bump(text):
    return PATTERN.sub("?v=173", text)


def targets(root=ROOT):
    return [*root.joinpath("dist").glob("*.js"), *root.joinpath("dist").glob("*.html"), *root.joinpath("dist").glob("*.css"),
            *root.joinpath("tests").glob("*.mjs"), *root.joinpath("tests").glob("*.js")]


if __name__ == "__main__":
    changed = 0
    for path in targets():
        text = path.read_bytes().decode("utf-8")  # 改行コードはそのまま残す
        updated = bump(text)
        if updated != text:
            path.write_bytes(updated.encode("utf-8"))
            changed += 1
    print("Version173 cache references updated in", changed, "files")
