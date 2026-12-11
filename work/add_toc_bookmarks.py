import argparse
import json
import os
import re
import sys
from pathlib import Path


ROOT = Path(__file__).resolve().parent.parent
LOCAL_DEPS = Path(__file__).resolve().parent / ".deps"
if LOCAL_DEPS.exists():
    sys.path.insert(0, str(LOCAL_DEPS))

from pypdf import PdfReader, PdfWriter  # noqa: E402


TOC_LINE = re.compile(
    r"^(?P<indent>[ \t]*)(?P<title>.+?)\s+(?P<printed_page>\d+)\s*$"
)


def positive_int(value: str) -> int:
    number = int(value)
    if number < 1:
        raise argparse.ArgumentTypeError("页码必须是从 1 开始的正整数")
    return number


def find_single_file(folder: Path, suffix: str) -> Path:
    matches = sorted(path for path in folder.glob(f"*{suffix}") if path.is_file())
    if len(matches) != 1:
        raise RuntimeError(
            f"Expected exactly one {suffix} file in {folder}, found {len(matches)}"
        )
    return matches[0]


def parse_toc(toc_path: Path, page_offset: int) -> list[dict]:
    entries = []
    seen_indents = set()

    for line_number, raw_line in enumerate(
        toc_path.read_text(encoding="utf-8-sig").splitlines(), start=1
    ):
        line = raw_line.rstrip()
        match = TOC_LINE.match(line)
        if not match:
            continue

        indent = len(match.group("indent").expandtabs(4))
        seen_indents.add(indent)
        entries.append(
            {
                "line": line_number,
                "indent": indent,
                "title": match.group("title").strip(),
                "printed_page": int(match.group("printed_page")),
            }
        )

    if not entries:
        raise RuntimeError(f"No numbered table-of-contents entries found in {toc_path}")

    level_by_indent = {
        indent: level
        for level, indent in enumerate(sorted(seen_indents), start=1)
    }
    for entry in entries:
        entry["level"] = level_by_indent[entry["indent"]]
        entry["pdf_page"] = entry["printed_page"] + page_offset

    normalize_level_jumps(entries)
    return entries


def normalize_level_jumps(entries: list[dict]) -> None:
    previous_raw_level = 0
    previous_level = 0
    for entry in entries:
        raw_level = entry["level"]
        if raw_level > previous_raw_level:
            entry["level"] = min(raw_level, previous_level + 1)
        elif raw_level == previous_raw_level:
            entry["level"] = previous_level
        else:
            entry["level"] = min(raw_level, previous_level)
        previous_raw_level = raw_level
        previous_level = entry["level"]


def adjust_pages_from(entries: list[dict], title_prefix: str, delta: int) -> None:
    matches = [
        index for index, entry in enumerate(entries)
        if entry["title"].startswith(title_prefix)
    ]
    if len(matches) != 1:
        raise RuntimeError(
            f"Expected one TOC entry starting with {title_prefix!r}, "
            f"found {len(matches)}"
        )
    for entry in entries[matches[0]:]:
        entry["printed_page"] += delta
        entry["pdf_page"] += delta


def clamp_pdf_pages(entries: list[dict], page_count: int) -> list[dict]:
    clamped = []
    for entry in entries:
        requested_page = entry["pdf_page"]
        actual_page = min(requested_page, page_count)
        if actual_page != requested_page:
            entry["pdf_page"] = actual_page
            clamped.append(
                {
                    "title": entry["title"],
                    "requested_page": requested_page,
                    "actual_page": actual_page,
                }
            )
    return clamped


def flatten_outline(reader: PdfReader, outline=None, level=0):
    if outline is None:
        outline = reader.outline

    result = []
    for node in outline:
        if isinstance(node, list):
            result.extend(flatten_outline(reader, node, level + 1))
            continue
        result.append(
            {
                "level": level,
                "title": str(node.title),
                "pdf_page": reader.get_destination_page_number(node) + 1,
            }
        )
    return result


def main():
    parser = argparse.ArgumentParser(
        description="按 TXT 目录为 PDF 添加可跳转书签"
    )
    parser.add_argument(
        "--toc-page",
        type=positive_int,
        default=1,
        help="用于对应关系的目录页码，默认 1",
    )
    parser.add_argument(
        "--pdf-page",
        type=positive_int,
        default=10,
        help="上述目录页码对应的 PDF 页码，默认 10",
    )
    parser.add_argument(
        "--pdf",
        help="要处理的 PDF 文件名；省略时要求 源文件 中只有一个 PDF",
    )
    parser.add_argument(
        "--toc",
        help="要处理的 TXT 目录文件名；省略时要求 目录txt 中只有一个 TXT",
    )
    parser.add_argument(
        "--adjust-from",
        help="从该标题前缀开始顺延目录页码",
    )
    parser.add_argument(
        "--adjust-pages",
        type=int,
        default=0,
        help="从 --adjust-from 指定条目开始的页码增量",
    )
    parser.add_argument(
        "--clamp-out-of-range",
        action="store_true",
        help="把超过 PDF 末页的书签目标锚定到最后一页",
    )
    args = parser.parse_args()
    if args.adjust_pages and not args.adjust_from:
        parser.error("--adjust-pages 必须与 --adjust-from 一起使用")
    page_offset = args.pdf_page - args.toc_page

    if args.pdf:
        source_pdf = ROOT / "源文件" / args.pdf
        if not source_pdf.is_file():
            raise FileNotFoundError(f"PDF not found: {source_pdf}")
    else:
        source_candidates = sorted(
            path
            for path in (ROOT / "源文件").glob("*.pdf")
            if path.is_file() and not path.stem.endswith("_带书签")
        )
        if len(source_candidates) != 1:
            raise RuntimeError(
                "Expected exactly one source PDF in 源文件, "
                f"found {len(source_candidates)}"
            )
        source_pdf = source_candidates[0]

    if args.toc:
        toc_path = ROOT / "目录txt" / args.toc
        if not toc_path.is_file():
            raise FileNotFoundError(f"TXT not found: {toc_path}")
    else:
        toc_path = find_single_file(ROOT / "目录txt", ".txt")

    output_pdf = source_pdf.with_name(f"{source_pdf.stem}_带书签.pdf")
    temporary_pdf = output_pdf.with_suffix(".pdf.part")

    entries = parse_toc(toc_path, page_offset)
    if args.adjust_from:
        adjust_pages_from(entries, args.adjust_from, args.adjust_pages)
    reader = PdfReader(str(source_pdf))
    page_count = len(reader.pages)

    clamped = []
    if args.clamp_out_of_range:
        clamped = clamp_pdf_pages(entries, page_count)
    out_of_range = [
        entry
        for entry in entries
        if not 1 <= entry["pdf_page"] <= page_count
    ]
    if out_of_range:
        details = ", ".join(
            f"{entry['title']}={entry['pdf_page']}" for entry in out_of_range
        )
        raise RuntimeError(f"Bookmark targets outside PDF page range: {details}")

    writer = PdfWriter()
    writer.clone_document_from_reader(reader)
    # The TXT is authoritative; drop any outline copied from the source PDF.
    writer._root_object.pop("/Outlines", None)

    parent_by_level = {}
    for entry in entries:
        level = entry["level"]
        parent = parent_by_level.get(level - 1) if level > 1 else None
        node = writer.add_outline_item(
            title=entry["title"],
            page_number=entry["pdf_page"] - 1,
            parent=parent,
            is_open=level == 1,
        )
        parent_by_level[level] = node
        for deeper_level in [key for key in parent_by_level if key > level]:
            del parent_by_level[deeper_level]

    try:
        with temporary_pdf.open("wb") as stream:
            writer.write(stream)
        os.replace(temporary_pdf, output_pdf)
    finally:
        if temporary_pdf.exists():
            temporary_pdf.unlink()

    check_reader = PdfReader(str(output_pdf))
    actual = flatten_outline(check_reader)
    expected = [
        {
            "level": entry["level"] - 1,
            "title": entry["title"],
            "pdf_page": entry["pdf_page"],
        }
        for entry in entries
    ]

    if len(check_reader.pages) != page_count:
        raise RuntimeError(
            f"Page count changed from {page_count} to {len(check_reader.pages)}"
        )
    if actual != expected:
        raise RuntimeError("Saved bookmarks do not exactly match the parsed TOC")

    report = {
        "source_pdf": str(source_pdf),
        "toc": str(toc_path),
        "output_pdf": str(output_pdf),
        "bookmark_count": len(actual),
        "page_count": page_count,
        "page_mapping": {
            "toc_page": args.toc_page,
            "pdf_page": args.pdf_page,
            "offset": page_offset,
        },
        "page_adjustment": {
            "from_title": args.adjust_from,
            "pages": args.adjust_pages,
        },
        "clamped_bookmarks": clamped,
        "levels": {
            str(level): sum(1 for item in actual if item["level"] == level)
            for level in sorted({item["level"] for item in actual})
        },
        "first": actual[0],
        "last": actual[-1],
    }
    report_path = Path(__file__).resolve().parent / "bookmark_report.json"
    report_path.write_text(
        json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8"
    )

    print(json.dumps(report, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
