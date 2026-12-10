"""v174: dist の ?v=1xx(100〜199)をすべて ?v=174 にそろえる。

東海道線(JR東日本区間・JR東海区間・JR西日本区間の京都〜米原・直通)と、中央線系統のメニュー分割
(中央東線/飯田線/中央西線)で service-catalog.js・final-app.js・station-voice-data.js などが変わったため、
ブラウザーのキャッシュに古いモジュールが残らないよう一括で上げる。テストの import も同じ番号にそろえる。
"""
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
PATTERN = re.compile(r"\?v=1\d\d(?![0-9a-z])")


def bump(text):
    return PATTERN.sub("?v=174", text)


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
    print("Version174 cache references updated in", changed, "files")
