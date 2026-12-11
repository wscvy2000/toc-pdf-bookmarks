# TXT 目录转 PDF 书签

读取 TXT 目录，为对应的 PDF 生成带可跳转书签的副本。源文件保持原样。

## 准备与目录结构

脚本按自身位置定位目录，整个文件夹放在哪里都能用。需要 Python 3.9 或更高版本。

换电脑有两种方式。直接复制文件夹，或者从 GitHub 拉取：

```powershell
git clone <仓库地址> 添加标签
cd 添加标签
pip install --target work/.deps pypdf
```

书籍的 PDF 和 TXT 不在仓库里，克隆后把对应的两个文件放进
`目录txt/` 和 `源文件/` 即可。依赖是需要单独装的：

```powershell
pip install --target work/.deps pypdf
```

依赖只装进 `work/.deps`，不改动系统环境，也不影响机器上的其他项目。

| 路径 | 用途 |
| --- | --- |
| `目录txt/` | 放入 TXT 目录，一行一条 |
| `源文件/` | 放入源 PDF；成品也输出到这里 |
| `work/add_toc_bookmarks.py` | 主脚本 |
| `work/.deps/` | 本地依赖（pypdf） |
| `work/bookmark_report.json` | 每次运行的结果报告 |

成品命名：原文件名去掉扩展名后加 `_带书签`。
`手册.pdf` 得到 `手册_带书签.pdf`；文件名本身已是 `.pdf.pdf` 时，
得到 `手册.pdf_带书签.pdf`。

## 三种页码

这是最容易搞错的地方，先分清再动手。

- **目录页码**：TXT 每行末尾的数字。
- **PDF 页码**：查看器里显示的物理页，书签指向的就是它。
- **印刷页码**：页面页脚印的数字，不参与任何计算。

`--toc-page 1 --pdf-page 18` 的意思是：TXT 里写着 1 的那一条，
应该跳到 PDF 的第 18 个物理页。

## 处理流程

1. 放文件：TXT 进 `目录txt/`，PDF 进 `源文件/`。
   一次只放一对，或运行时用 `--pdf` / `--toc` 指明。
2. 定映射：确认目录页码 1 对应 PDF 第几页，传给 `--toc-page` / `--pdf-page`。
3. 跑脚本：见下面的常用命令。
4. 自动校验：脚本从成品重新读出书签，逐条比对标题、层级和目标页，
   并确认页数未变；不一致直接报错，不留半成品。
5. 取结果：成品在 `源文件/`，实际参数和条目统计看 `work/bookmark_report.json`。

## 常用命令

在项目根目录执行。默认用 `目录txt/` 和 `源文件/` 里各一个文件。

```powershell
# 目录页码 1 对应 PDF 第 18 页
python work/add_toc_bookmarks.py --toc-page 1 --pdf-page 18

# 从“4.3.2”这一条开始，后面所有条目页码减 8
python work/add_toc_bookmarks.py --toc-page 1 --pdf-page 18 --adjust-from 4.3.2 --adjust-pages -8

# 超出末页的条目锚定到最后一页（仅在明确要求时使用）
python work/add_toc_bookmarks.py --toc-page 1 --pdf-page 18 --clamp-out-of-range

# 同时有多本书时，指明用哪一个
python work/add_toc_bookmarks.py --pdf "书名.pdf" --toc "书名目录.txt" --toc-page 1 --pdf-page 14
```

## 参数

| 参数 | 默认值 | 说明 |
| --- | --- | --- |
| `--toc-page` | 1 | 用于建立对应关系的目录页码 |
| `--pdf-page` | 10 | 上述目录页码对应的 PDF 物理页 |
| `--pdf` | 自动 | PDF 文件名，相对 `源文件/` |
| `--toc` | 自动 | TXT 文件名，相对 `目录txt/` |
| `--adjust-from` | 无 | 从此标题前缀开始顺延页码，必须唯一匹配 |
| `--adjust-pages` | 0 | 顺延的增量，可为负数，需与 `--adjust-from` 同用 |
| `--clamp-out-of-range` | 关闭 | 越界条目改指最后一页，默认是直接报错 |

以 `python work/add_toc_bookmarks.py --help` 的输出为准。

## TXT 格式

一行一条，标题在前、页码在行尾，缩进表示层级：

```
1 总论 1
  1.1 地基处理的目的 2
    1.1.1 地基处理的定义 3
```

页码支持任意位数；缩进层级跳级会被自动规范化为逐级下降。
不符合上述格式的行会被跳过。

## 结果报告

`work/bookmark_report.json` 记录本次运行的真实情况：

- `bookmark_count` / `page_count`：书签数与 PDF 页数
- `page_mapping`：本次生效的目录页、PDF 页及偏移
- `page_adjustment`：起点标题与实际增量
- `clamped_bookmarks`：被锚定到末页的条目
- `first` / `last`：首尾书签，用于快速核对

脚本写完会重新打开成品，逐条比对标题、层级和目标页，并确认页数未变。
比对不通过时会报错，不会留下半成品。

## 自检

```powershell
python work/test_page_adjustment.py
python work/test_page_limits.py
python work/test_level_normalization.py
```

换一本新书时，按顺序确认：

- `目录txt/` 和 `源文件/` 里只留这次要用的文件
- 映射是明确给出的，没有沿用默认的 1→10
- 报告里 `first` / `last` 落在预期位置
- `clamped_bookmarks` 为空；非空说明有页码越界

## 常见问题

| 报错 | 处理 |
| --- | --- |
| `Expected exactly one ... file` | 目录里有多份文件，用 `--pdf` / `--toc` 指明 |
| `Bookmark targets outside PDF page range` | 映射有误；确认后确实要锚到末页再加 `--clamp-out-of-range` |
| `Expected one TOC entry starting with ...` | 前缀不存在或匹配到多条，把前缀写得更精确 |
| `No numbered table-of-contents entries found` | 检查 TXT 是否每行以页码结尾、编码是否正常 |
| 书签层级或排序不对 | 检查 TXT 的缩进是否代表层级 |

## 边界

只按 TXT 给出的页码建书签，不核对书籍正文。
若 TXT 页码本身有偏差，用 `--adjust-from` / `--adjust-pages` 校正。
