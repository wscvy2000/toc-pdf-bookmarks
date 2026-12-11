import sys
from pathlib import Path


WORK = Path(__file__).resolve().parent
sys.path.insert(0, str(WORK / ".deps"))
sys.path.insert(0, str(WORK))

from add_toc_bookmarks import normalize_level_jumps  # noqa: E402


entries = [
    {"title": "4..3 排水固结法的设计与计算", "level": 1},
    {"title": "4.3.1 竖井排水法", "level": 3},
    {"title": "4.3.2 预压法", "level": 3},
    {"title": "4.4 施工工艺", "level": 2},
]

normalize_level_jumps(entries)

assert [entry["level"] for entry in entries] == [1, 2, 2, 2]

print("level normalization test passed")
