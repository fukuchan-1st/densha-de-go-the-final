"""v172: dist の ?v=1xx(100〜199)をすべて ?v=172 にそろえる。

中央西線の 313系(運転台・収録音・普通/快速)、dv2 話者の駅名喚呼、延長区間(多治見〜中津川)の
ドア側の修正で final-panel.js・final-audio.js・local-bve-routes.js などが変わったため、
ブラウザーのキャッシュに古いモジュールが残らないよう一括で上げる。テストの import も同じ番号にそろえる。
v170(名鉄犬山線・各務原線)と v171(東海道線の分割)は別の作業が使う予定なので飛ばす。

使い方: python tools/cache172.py [リポジトリの根(省略時はこのファイルの親)]
"""
import re
import sys
from pathlib import Path

ROOT = Path(sys.argv[1]) if len(sys.argv) > 1 else Path(__file__).resolve().parents[1]
PATTERN = re.compile(r"\?v=1\d\d(?![0-9a-z])")
changed = 0
for path in [*ROOT.joinpath("dist").glob("*.js"), *ROOT.joinpath("dist").glob("*.html"), *ROOT.joinpath("dist").glob("*.css"), *ROOT.joinpath("tests").glob("*.mjs"), *ROOT.joinpath("tests").glob("*.js")]:
    text = path.read_bytes().decode("utf-8")  # 改行コードはそのまま残す
    updated = PATTERN.sub("?v=172", text)
    if updated != text:
        path.write_bytes(updated.encode("utf-8"))
        changed += 1
print("Version172 cache references updated in", changed, "files")
