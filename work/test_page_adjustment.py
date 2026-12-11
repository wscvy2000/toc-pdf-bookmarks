import sys
from pathlib import Path


WORK = Path(__file__).resolve().parent
sys.path.insert(0, str(WORK / ".deps"))
sys.path.insert(0, str(WORK))

from add_toc_bookmarks import adjust_pages_from  # noqa: E402


entries = [
    {"title": "6.3.5 钢质波纹板涵洞", "printed_page": 937, "pdf_page": 199},
    {"title": "6.3.6 钢筋混凝土盖板涵", "printed_page": 943, "pdf_page": 205},
    {"title": "7 路面结构与材料设计", "printed_page": 966, "pdf_page": 228},
]

adjust_pages_from(entries, "6.3.6", 1)

assert entries[0]["printed_page"] == 937
assert entries[0]["pdf_page"] == 199
assert entries[1]["printed_page"] == 944
assert entries[1]["pdf_page"] == 206
assert entries[2]["printed_page"] == 967
assert entries[2]["pdf_page"] == 229

print("page adjustment test passed")
