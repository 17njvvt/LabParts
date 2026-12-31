# LabParts

Keep equipment notes in ordinary folders. Search human-readable cards by part ID, title, model, category, tags, headings and relative path. No server, database or background indexing.

**Python 3.10+ · Standard library only · MIT**  
Download the repository and open a terminal in its root. Use `python labparts.py --help` to see all options. On Windows, `py -3` can replace `python`.

## Quick start

```console
python labparts.py examples
python labparts.py examples analog 光学
python labparts.py examples --any 光学 量程 --format json
python labparts.py examples --format md --out catalog.md
```

The first query lists two fictional cards. Searching for both `analog` and `光学` returns **DEMO-01**. With `--any` a single matching term suffices. JSON output lists the matching fields for each query term.

## Write a card

Create a UTF-8 file named `probe.part.md` in your chosen directory.

```markdown
# Example probe

ID: TOOL-003
Category: Instruments
Model: Probe-3
Tags: optics, light, 光学

## Maintenance

Free text remains in this file.
```

The first level-one heading and a unique ID are required. IDs start with an ASCII letter or digit and may contain letters, digits, periods, underscores and hyphens, up to 64 characters. ID comparison ignores case. Put each field on its own line only once. Tags accept English and Chinese commas. Matching uses Unicode NFKC normalization and case folding.

## Data boundaries

- The scanner reads ordinary `*.part.md` cards up to 1 MiB in a trusted local directory. It skips dot-prefixed paths and detected links. A folder scan is not a security sandbox.
- Level-two headings and recognized field lines anywhere in a card are indexed. Other body text and attachments are excluded. Store private text separately from headings and fields.
- Each query scans the folder again. Existing outputs cannot be overwritten. Duplicate IDs, invalid cards or I/O errors exit with code 2. An empty result is valid.
- Catalogs can reveal relative paths, part names and inventory information. Review before sharing. No inventory counts, purchasing or synchronization.

## 中文使用说明

使用普通文件夹保存卡片，不需要数据库。把样例复制到自己的目录，每条资料使用独立的 `.part.md` 文件。一级标题是名称，ID 必填且不能重复。支持中文关键词、全角字符和多词检索，默认要求所有词命中，`--any` 允许任意词命中。使用 `--format json` 查看匹配原因，或用 `--format md` 生成表格。只处理新卡片格式，不会导入旧库存或更改原始资料。

## Development

Run `python -B -m unittest discover -v` from the repository root. See [contribution notes](CONTRIBUTING.md) and [license](LICENSE).

本项目使用 Python 3.10 或更高版本，无需安装第三方依赖。在项目根目录运行以上命令。请只在反馈中提供可公开的最小合成示例。
