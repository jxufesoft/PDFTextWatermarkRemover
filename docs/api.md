# 接口与详细设计

| 项目 / 版本 | PDF通用文字水印去除工具 / 1.0.0 |
| --- | --- |
| 文档版本 | 1.0 |
| 关联设计 | [设计说明书](design.md) |

本文档给出 `app.core` 的公开接口、GUI/CLI 的调用约定、事件协议与数据格式，
供二次开发、脚本集成与维护使用。**除标注「内部」外，列出的函数与方法在 1.0.x 内保持签名兼容。**

## 1. 包结构

```
app/
├── __init__.py          __version__ = "1.0.0"
├── core/
│   ├── __init__.py      导出 watermark 的公开符号
│   ├── watermark.py     remove_watermark / scan_watermark / RemoveResult
│   ├── batch.py         BatchOptions / BatchRunner / FileOutcome / BatchSummary / 事件常量
│   ├── paths.py         app_data_dir / build_output_name / expand_inputs 等
│   ├── settings.py      Settings
│   ├── logging_setup.py setup_logging / log_file_path
│   └── cleanup.py       clean_all / clean_logs / clean_temp
├── ui/
│   ├── main_window.py   MainWindow
│   ├── worker.py        WatermarkWorker（QThread）
│   ├── widgets.py       FileTable / LogPanel
│   ├── theme.py         样式表与颜色常量
│   └── icons.py         图标（SVG）
└── cli.py               build_parser / main
```

## 2. 去水印核心 API（`app.core.watermark`）

### 2.1 常量

| 常量 | 值 | 含义 |
| --- | --- | --- |
| `DEFAULT_TILT_THRESHOLD` | `0.35` | 倾斜阈值（矩阵 b/c 绝对值） |
| `DEFAULT_COLOR_THRESHOLD` | `0.2` | 颜色阈值（分量下界） |
| `GRAY_TOLERANCE` | `0.25` | 近似灰色的最大分量差 |
| `MAX_XOBJECT_DEPTH` | `6` | Form XObject 递归深度上限 |
| `STATUS_REMOVED` | `"removed"` | 已删除水印并写出文件 |
| `STATUS_CLEAN` | `"clean"` | 未发现水印（默认不落盘） |
| `STATUS_SKIPPED` | `"skipped"` | 预留状态（批处理内部保留） |
| `STATUS_FAILED` | `"failed"` | 处理失败 |
| `STATUS_CANCELLED` | `"cancelled"` | 用户取消 |
| `TEXT_OPERATORS` | `("Tj","TJ","'","\"")` | 文本绘制算子 |
| `COLOR_OPERATORS` | `("g","G","rg","RG","k","K","sc","SC","scn","SCN")` | 颜色算子 |

### 2.2 `RemoveResult`

```python
@dataclass
class RemoveResult:
    status: str                      # STATUS_*
    removed: int = 0                 # 删除的文字算子数
    pages: int = 0                   # 页数
    remaining: int = 0               # 剩余文字算子数（正文）
    output_path: Optional[str] = None
    message: str = ""                # 面向用户的说明
```

属性：

- `ok -> bool`：`status in (removed, clean)`；
- `was_watermarked -> bool`：`status == removed`。

### 2.3 `remove_watermark`

```python
from app.core.watermark import remove_watermark

result = remove_watermark(
    src, dst=None, *,
    tilt_threshold=0.35,
    color_threshold=0.2,
    overwrite=False,
    password=None,
    process_xobjects=True,
    copy_if_clean=False,
    progress=None,
    cancel=None,
) -> RemoveResult
```

| 参数 | 类型 | 默认 | 说明 |
| --- | --- | --- | --- |
| `src` | `str` | — | 源 PDF 路径；不存在时返回 `failed` |
| `dst` | `Optional[str]` | `None` | 输出路径；`None` 表示与源相同（需 `overwrite=True`） |
| `tilt_threshold` | `float` | `0.35` | 倾斜阈值 |
| `color_threshold` | `float` | `0.2` | 颜色阈值 |
| `overwrite` | `bool` | `False` | 允许 dst==src（原子替换） |
| `password` | `Optional[str]` | `None` | 加密 PDF 的密码 |
| `process_xobjects` | `bool` | `True` | 是否递归处理 Form XObject |
| `copy_if_clean` | `bool` | `False` | 无水印时是否仍写出副本 |
| `progress` | `Optional[Callable[[int,int],None]]` | `None` | 每页回调（已处理页数, 总页数） |
| `cancel` | `Optional[Callable[[],bool]]` | `None` | 返回 True 时在页边界取消 |

返回 `RemoveResult`；**不抛异常**，所有失败都编码为 `status=failed`。

### 2.4 `scan_watermark`

```python
from app.core.watermark import scan_watermark

info = scan_watermark(path, tilt_threshold=0.35, color_threshold=0.2,
                      password=None, process_xobjects=True)
# {"pages": 8, "watermark_text": 256, "total_text": 3352}
```

只统计、不落盘；读取失败时返回全 0 字典。

## 3. 批量与配置 API

### 3.1 `BatchOptions`

```python
@dataclass
class BatchOptions:
    output_mode: str = "source"     # "source" | "custom"
    output_dir: str = ""            # output_mode=custom 时使用
    suffix: str = "_无水印"
    overwrite: bool = False
    tilt_threshold: float = 0.35
    color_threshold: float = 0.2
    process_xobjects: bool = True
    copy_if_clean: bool = False
    password: Optional[str] = None
```

方法 `target_for(src: str) -> str`：计算输出路径，规则见 [设计 3.5](design.md#35-输出路径决策)。

### 3.2 `BatchRunner`

```python
runner = BatchRunner(options)
files = runner.prepare(["a.pdf", "文件夹"])     # 展开并去重，只展开目录内一层
summary = runner.run(files, on_event=cb, cancel=lambda: False) -> BatchSummary
```

- `prepare(inputs) -> list[str]`：调用 `expand_inputs`；
- `run(inputs, on_event=None, cancel=None) -> BatchSummary`：逐文件处理并上报事件；
  `on_event(event: str, payload: dict)` 的异常被捕获忽略；
- `FileOutcome(src, dst, status, removed=0, pages=0, message="")`：单文件结果，
  属性 `name`（文件名）与 `ok`；
- `BatchSummary(total, watermarked, clean, failed, cancelled, outcomes)`：
  属性 `processed`、`succeeded`、`failed_names`，方法 `describe() -> str`。

### 3.3 事件协议

| 事件常量 | 事件名 | payload 键 |
| --- | --- | --- |
| `EVENT_FILE_START` | `file_start` | `index`（0 起）、`total`、`src`、`dst`、`name` |
| `EVENT_PROGRESS` | `progress` | `index`、`total`、`page`（1 起）、`pages` |
| `EVENT_FILE_DONE` | `file_done` | `index`、`total`、`outcome: FileOutcome` |
| `EVENT_SUMMARY` | `summary` | `summary: BatchSummary` |

界面线程在 `_on_worker_event` 中处理上述事件（`_handle_file_done` 更新表格与进度）。

### 3.4 `Settings`

```python
s = Settings.load()          # 文件不存在/损坏 → 默认值
s.normalize()                # 非法值归一化
s.save()                     # 原子写入，返回 bool
```

字段（`settings.json`，UTF-8）：

| 字段 | 类型 | 默认 | 允许范围 / 说明 |
| --- | --- | --- | --- |
| `geometry` | str | `""` | 主窗口 geometry 的 base64 |
| `theme` | str | `"light"` | `light` / `dark` |
| `output_mode` | str | `"source"` | `source` / `custom`；custom 但无目录时回落 source |
| `output_dir` | str | `""` | 不存在时清空 |
| `suffix` | str | `"_无水印"` | 空串回落默认值 |
| `overwrite` | bool | `False` | 覆盖源文件 |
| `tilt_threshold` | float | `0.35` | 0.05–0.95 |
| `color_threshold` | float | `0.2` | 0.05–0.95 |
| `process_xobjects` | bool | `True` | 处理 XObject |
| `copy_if_clean` | bool | `False` | 无水印也输出 |
| `log_level` | str | `"INFO"` | DEBUG/INFO/WARNING/ERROR |
| `log_keep_days` | int | `14` | 1–365 |
| `log_max_mb` | int | `20` | 1–4096 |
| `temp_keep_hours` | int | `24` | 1–720 |
| `last_open_dir` | str | `""` | 上次打开输出目录的位置 |

示例：

```json
{
  "geometry": "AdnQywAD...",
  "theme": "light",
  "output_mode": "source",
  "output_dir": "",
  "suffix": "_无水印",
  "overwrite": false,
  "tilt_threshold": 0.35,
  "color_threshold": 0.2,
  "process_xobjects": true,
  "copy_if_clean": false,
  "log_level": "INFO",
  "log_keep_days": 14,
  "log_max_mb": 20,
  "temp_keep_hours": 24,
  "last_open_dir": ""
}
```

### 3.5 路径与清理工具

| 函数 | 签名 | 说明 |
| --- | --- | --- |
| `app_data_dir` | `() -> str` | 应用数据目录（按平台） |
| `logs_dir` / `temp_dir` / `settings_path` | `(data_dir=None) -> str` | 子路径 |
| `ensure_dir` | `(path: str) -> str` | 创建目录并返回 path |
| `sanitize_name` | `(name: str) -> str` | 替换 Windows 非法字符、去首尾空白/点 |
| `truncate_utf8` | `(text: str, limit_bytes=240) -> str` | 按 UTF-8 字节截断，不切坏字符 |
| `build_output_name` | `(src_stem, suffix="_无水印", ext=".pdf") -> str` | 生成输出文件名 |
| `unique_path` | `(path: str) -> str` | 重名时追加 ` (1)`、` (2)`… |
| `is_pdf` | `(path: str) -> bool` | 扩展名判断（大小写不敏感） |
| `expand_inputs` | `(paths) -> list[str]` | 展开目录内一层 PDF，按 realpath 去重 |
| `format_size` | `(num_bytes: float) -> str` | `1.2 MB` 形式 |
| `depth_prefix` | `(path, base) -> str` | base 下返回相对路径 |
| `clean_all` | `(data_dir, keep_days=14, max_log_mb=20, temp_keep_hours=24) -> Dict` | 清理并返回统计 |
| `setup_logging` | `(data_dir=None, level="INFO", max_mb=20, backups=5, console=True) -> str` | 滚动文件日志，返回路径 |

## 4. 命令行接口

### 4.1 用法

```bash
watermark-remover [选项] 输入 [输入 ...]

# 常用示例
watermark-remover ~/公文/2026/*.pdf                 # 输出到源目录
watermark-remover 文件夹 -o ~/桌面/输出 -s _clean    # 输出到指定目录并改后缀
watermark-remover 文件夹 --dry-run                   # 只统计水印，不写文件
watermark-remover 文件.pdf --overwrite               # 直接覆盖源文件
python main.py --cli 文件.pdf --dry-run              # 源码方式
```

### 4.2 参数

| 参数 | 默认 | 说明 |
| --- | --- | --- |
| `inputs` | — | PDF 文件或包含 PDF 的目录（可多个） |
| `-o, --outdir` | 源目录 | 统一输出目录（未指定时与源文件同目录） |
| `-s, --suffix` | `_无水印` | 输出文件名后缀 |
| `--overwrite` | 关 | 直接覆盖源文件 |
| `--dry-run` | 关 | 只报告水印/正文文字数，不落盘 |
| `--copy-clean` | 关 | 无水印文件也复制到输出目录 |
| `--tilt` | `0.35` | 倾斜阈值 |
| `--color` | `0.2` | 颜色阈值 |
| `--no-xobjects` | 关 | 不处理 Form XObject 内水印 |
| `--log-level` | `INFO` | DEBUG/INFO/WARNING/ERROR |
| `--version` | — | 打印版本后退出 |
| `-h, --help` | — | 帮助 |

### 4.3 退出码

| 退出码 | 含义 |
| --- | --- |
| 0 | 全部成功（`failed == 0` 且未取消） |
| 1 | 存在失败文件，或用户取消 |
| 2 | 未提供输入，或输入中没有 PDF |

### 4.4 输出格式

```
[去水印] /home/u/下载/通知.pdf -> /home/u/下载/通知_无水印.pdf  已删除 256 处水印文字
[无水印] /home/u/下载/发票.pdf -> -  未检测到符合特征的水印，已跳过
[失败]   /home/u/下载/加密.pdf -> -  PDF 已加密，需要密码

共 3 个文件：去水印 1、无水印 1、失败 1
```

dry-run：

```
/home/u/下载/通知.pdf  页数=8  水印文字=256  正文文字=3096

合计水印文字: 256 处
```

## 5. GUI 接口（`app.ui`）

- `MainWindow(settings: Settings, data_dir: str, parent=None)`；
- `add_files(paths: Iterable[str]) -> int`：添加文件，返回新增数量（自动去重）；
- `start_processing() -> None`：从界面选项构造 `BatchOptions` 并启动工作线程；
- `cancel_processing() -> None`：请求取消；
- `open_output_dir() -> None`：打开输出目录；
- `WatermarkWorker(options: BatchOptions, inputs: list, parent=None)`：`QThread`；
  - `Signal(str, object) notify`；
  - `cancel() -> None`；`is_cancelled() -> bool`；
  - 异常时发 `("error", {"message": ...})`。

## 6. 兼容性说明

- 文件格式：Python 3.8+，类型标注使用 `from __future__ import annotations`；
- 界面依赖 PySide6-Essentials 6.6.3.1；PDF 依赖 pikepdf 9.2.1（9.x 范围内兼容）；
- `app.core` 无 Qt 依赖，可在无界面服务器中直接导入；
- 1.0.x 内新增参数时必须带默认值，返回结构只增不改。
