# LabParts

Keep equipment notes in ordinary folders. Search human-readable cards by part ID, title, model, category, tags, headings and relative path. No server, database or background indexing.

**v0.1.0 · Python 3.10+ · Standard library only · MIT**
Download the repository and open a terminal in its root. Use `python labparts.py --help` to see all options. On Windows, `py -3` can replace `python`.

## Quick start

```console
python labparts.py examples
python labparts.py examples analog 光学
python labparts.py examples --any 光学 量程 --format json
python labparts.py examples --format md --out catalog.md
```

The first query lists two fictional cards. Searching for both `analog` and `光学` returns **DEMO-01**. With `--any` a single matching term suffices. JSON output lists the matching fields for each query term.

## Validate and filter a collection

```console
python labparts.py --version
python labparts.py examples --check
python labparts.py examples --check --format json
python labparts.py examples --tag analog --tag 光学 --category Sensors
python labparts.py examples --tag analog --format csv --out parts.csv
```

**Validation** scans the whole folder. The bundled examples yield `Parsed 2 cards, 0 problems`. A JSON check returns `parsed` (cards parsed successfully, including duplicate IDs) and `errors` (one problem per invalid card and one per duplicate ID group with relative paths). A check writes to standard output and accepts only text or JSON. Directory access errors can stop the scan. Regular searches stop before export if the catalog is invalid.

**Exact filters** compare the full category and each required tag after Unicode normalization and case folding. Repeat `--tag` to require all listed tags. The example matches **DEMO-01**. The `--any` option applies only to free-text terms. Use `--category ""` to find cards with an empty or missing category.

**CSV export** writes UTF-8 columns `id,name,model,category,tags`. Paths, headings, free text and search terms stay out of the CSV. Control characters are replaced with spaces. Cells starting with `=`, `+`, `-` or `@` after normalization and trimming are prefixed with an apostrophe to reduce formula interpretation. Review the file and import columns as text in your spreadsheet application, particularly for leading zeros. For exact field values use JSON, which includes relative paths and section headings.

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

### 批量检查与导出

1. 用 `python labparts.py examples --check` 批量检查卡片。检查失败时返回状态码 **2**，列出各异常卡片和重复 ID 对应的相对路径。加 `--format json` 可获得结构化结果，其中 `parsed` 包含能正常解析但 ID 重复的卡片。检查模式只输出到终端，不能与检索和文件导出混用。
2. 用 `--tag analog --tag 光学 --category Sensors` 精确筛选示例卡片 **DEMO-01**。多个标签必须全部命中，`--any` 仅影响自由关键词。
3. 用 `--format csv --out parts.csv` 新建 UTF-8 表格。表格只含编号、名称、型号、分类和标签。可能被解析为公式的字段会加英文单引号前缀。建议按文本列导入，并在分享前核对这些字段是否含有敏感信息。

## Development

Run `python -B -m unittest discover -v` from the repository root. See [contribution notes](CONTRIBUTING.md) and [license](LICENSE).

本项目使用 Python 3.10 或更高版本，无需安装第三方依赖。在项目根目录运行以上命令。请只在反馈中提供可公开的最小合成示例。
