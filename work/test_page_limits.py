import sys
from pathlib import Path


WORK = Path(__file__).resolve().parent
sys.path.insert(0, str(WORK / ".deps"))
sys.path.insert(0, str(WORK))

from add_toc_bookmarks import clamp_pdf_pages  # noqa: E402


entries = [
    {"title": "有效条目", "pdf_page": 100},
    {"title": "超出末页", "pdf_page": 831},
]

clamped = clamp_pdf_pages(entries, 802)

assert entries[0]["pdf_page"] == 100
assert entries[1]["pdf_page"] == 802
assert clamped == [
    {"title": "超出末页", "requested_page": 831, "actual_page": 802}
]

print("page limit test passed")
