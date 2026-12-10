"""v169: dist の ?v=1xx(100〜199)をすべて ?v=169 にそろえる。

名鉄2000系の運転台取り込みと 383系の運転台の表示範囲の修正で final-panel.js と車両レシピが変わったため、
ブラウザーのキャッシュに古いモジュールが残らないよう一括で上げる。テストの import も同じ番号にそろえる。
"""
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
PATTERN = re.compile(r"\?v=1\d\d(?![0-9a-z])")
changed = 0
for path in [*ROOT.joinpath("dist").glob("*.js"), *ROOT.joinpath("dist").glob("*.html"), *ROOT.joinpath("dist").glob("*.css"), *ROOT.joinpath("tests").glob("*.mjs"), *ROOT.joinpath("tests").glob("*.js")]:
    text = path.read_bytes().decode("utf-8")  # 改行コードはそのまま残す
    updated = PATTERN.sub("?v=169", text)
    if updated != text:
        path.write_bytes(updated.encode("utf-8"))
        changed += 1
print("Version169 cache references updated in", changed, "files")
