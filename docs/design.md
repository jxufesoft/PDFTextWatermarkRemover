# 设计说明书（SDD）

| 项目 | 内容 |
| --- | --- |
| 产品 / 版本 | PDF通用文字水印去除工具 / 1.0.0 |
| 文档版本 / 状态 | 1.0 / 正式 |
| 关联需求 | [需求规格说明书](requirements.md) |
| 更新日期 | 2026-12-14 |

## 1. 概述

### 1.1 设计目标

1. **删水印不伤正文**：只丢弃满足「倾斜 + 浅色」双条件的文字算子，其余算子原样保留；
2. **可回退**：输出由替换源文件改为「同目录临时文件 → 原子替换」，任何一步失败都不会破坏源文件；
3. **核心与界面解耦**：`app/core` 不导入 Qt，可被 CLI、测试、脚本直接复用；
4. **跨平台一致**：同一套 Python 代码，通过 PyInstaller + 平台安装器分发；
5. **可观测**：批量处理通过事件协议同时驱动界面与命令行，日志记录全部关键路径。

### 1.2 设计原则

- **默认安全**：默认不覆盖源文件；无水印文件不落盘；目标重名自动改名；
- **失败隔离**：单文件异常不中断整批；单页解析异常不中断整文件；
- **最小依赖**：仅 pikepdf 与 PySide6-Essentials 两个运行期依赖（PyInstaller 打包后为单文件）；
- **先写后换**：任何输出都先写临时文件，校验替换成功后才删除旧文件。

## 2. 模块设计

### 2.1 目录结构

```
PDFTextWatermarkRemover/
├── app/
│   ├── core/                 业务核心（不依赖 GUI）
│   │   ├── watermark.py      去水印算法与扫描
│   │   ├── batch.py          批量编排、事件协议、汇总统计
│   │   ├── paths.py          路径、文件名、目录展开
│   │   ├── settings.py       设置持久化（settings.json）
│   │   ├── logging_setup.py  滚动日志
│   │   └── cleanup.py        过期日志与临时文件清理
│   ├── ui/                   PySide6 界面
│   │   ├── main_window.py    主窗口（列表、选项、进度、日志）
│   │   ├── widgets.py        文件表格、日志面板等自定义控件
│   │   ├── worker.py         QThread 工作线程（封装 BatchRunner）
│   │   ├── theme.py          浅色主题样式表
│   │   └── icons.py          程序图标（SVG 内嵌）
│   └── cli.py                命令行入口
├── main.py                   统一入口（GUI / --cli / --version）
├── bootstrap.py              源码运行的环境自举（venv、依赖、桌面启动器）
├── packaging/                打包脚本与 spec
├── tests/                    pytest 用例
└── docs/                     文档与截图
```

![分层架构](images/arch.png)

*图 1 分层架构：表现层 / 编排层 / 核心层 / 基础设施*

### 2.2 模块职责

| 模块 | 职责 | 关键接口 | 依赖 |
| --- | --- | --- | --- |
| `core/watermark.py` | 判定与删除水印、扫描统计、原子写回 | `remove_watermark`、`scan_watermark`、`RemoveResult` | pikepdf |
| `core/batch.py` | 展开输入、计算输出路径、逐文件调度、事件上报、汇总 | `BatchOptions`、`BatchRunner`、`FileOutcome`、`BatchSummary` | watermark、paths |
| `core/paths.py` | 应用数据目录、文件名清洗/截断、输出名生成、唯一化、目录展开（一层） | `app_data_dir`、`build_output_name`、`expand_inputs` | 标准库 |
| `core/settings.py` | 用户设置的读取、校验归一化、原子保存 | `Settings.load/save/normalize` | paths |
| `core/logging_setup.py` | 控制台 + 滚动文件日志 | `setup_logging` | 标准库 |
| `core/cleanup.py` | 按保留期清理日志与临时文件 | `clean_all` | paths |
| `ui/main_window.py` | 主窗口布局、交互、事件处理、设置持久化 | `add_files`、`start_processing`、`cancel_processing` | core、widgets、worker |
| `ui/worker.py` | 在子线程运行 BatchRunner，转发事件与结果 | `WatermarkWorker.notify` | batch |
| `ui/widgets.py` | 文件表格、日志面板、确认对话框 | `FileTable`、`LogPanel` | Qt |
| `cli.py` | 参数解析、dry-run、退出码 | `main` | core |

**依赖方向**：`ui → core`、`cli → core`，反向禁止；`core` 内部按 `watermark → batch → paths/settings` 单向依赖。
测试与文档脚本直接依赖 `core`，可脱离 Qt 运行。

### 2.3 入口设计

`main.py` 是第一入口：

1. `--version`：打印 `watermark-remover 1.0.0` 后退出（不加载 Qt）；
2. `--cli`：转交 `app.cli.main` 并透传参数；
3. 其他：初始化 `QApplication`、样式表、字体，构造 `MainWindow(Settings.load(), app_data_dir())`；
4. GUI 模式下，若命令行携带 `.pdf` 路径，则自动 `add_files` 载入队列。

`bootstrap.py` 仅用于源码分发（非安装包）：创建 `.venv`、用镜像安装依赖、启动程序、生成桌面启动器；支持 `--check/--offline/--no-launcher`。

## 3. 关键流程

### 3.1 应用启动

```
启动 → 解析 --version/--cli（命中即分流）
     → 创建应用数据目录 / logs / temp
     → setup_logging(滚动 20MB×5) + clean_all(日志14天/临时24小时)
     → Settings.load()（非法值归一化）
     → 构建 MainWindow（恢复几何与选项）→ 事件循环
```

运行期间每 30 分钟触发一次 `clean_all`，避免长时间运行导致临时文件堆积。

### 3.2 单文件处理流程

![单文件处理流程](images/flow.png)

*图 2 单文件处理流程*

1. 校验源文件存在；确定目标路径（覆盖模式时 dst=src）；
2. 打开 PDF（可选密码）。打开失败 → `failed` 并附原因；
3. 逐页处理：对页面内容流与全部 Form XObject 内容流执行状态机过滤，累计 `removed` 与 `total`；
4. 每页结束回调 `progress(page, pages)`；每页入口检查 `cancel()`；
5. 若无删除且未开启「无水印也输出副本」→ 返回 `clean`（不落盘）；
6. 否则写同目录 `.part` 临时文件 → 复制源文件权限位 → `os.replace` 原子替换；
7. 返回 `RemoveResult`。

### 3.3 批量处理流程

```
UI/CLI ── BatchOptions ──▶ BatchRunner.run(files, on_event, cancel)
                              │
                    ┌─────────┴─────────┐
                    ▼                   ▼
            target_for(src)      逐文件循环
              (输出路径)             │
                    │               ├─ 事件 file_start {index,total,src,dst,name}
                    │               ├─ remove_watermark(progress=cancel=...)
                    │               ├─ 事件 progress {index,total,page,pages}
                    │               ├─ 异常 → FileOutcome(failed)（不中断）
                    │               └─ 事件 file_done {index,total,outcome}
                    │
                    ▼
              事件 summary {summary}  →  UI 汇总 / CLI 打印 BatchSummary.describe()
```

事件回调异常会被捕获并忽略（`_emit` 内 `try/except`），保证界面故障不会影响批处理本身。

### 3.4 取消流程

- 界面点击「取消」→ 置位 `threading.Event` → 工作线程在**页边界**检查 `cancel()`；
- 当前文件返回 `cancelled`，工作线程跳出循环，已处理的文件保持结果；
- 未处理的文件在表格中保持「待处理」状态。

### 3.5 输出路径决策

| 场景 | 输出路径 |
| --- | --- |
| 源目录模式 | `dirname(src) / 主文件名 + suffix + .pdf`，重名时追加 ` (2)` 等 |
| 指定目录模式 | `output_dir / 同上`；目录不存在时在写入阶段创建 |
| 覆盖模式 | `目标目录 / 原名`（源目录模式下即源文件本身），配对二次确认 |
| 无水印（未勾选复制） | 不产生文件，状态「无水印」 |

## 4. 核心算法与判定规则

### 4.1 内容流状态机

对每条指令按操作符处理，维护「当前颜色」与「当前倾斜」两个状态，并用栈支持 `q/Q`：

| 操作符 | 处理 | 说明 |
| --- | --- | --- |
| `q` | 压栈（颜色、倾斜、CTM） | 图形状态进入嵌套作用域 |
| `Q` | 弹栈 | 恢复外层状态；空栈时忽略 |
| `cm` | 更新倾斜状态（取 b、c 分量） | 常见：平移/缩放矩阵 b=c=0，不影响判定 |
| `Tm` | 更新倾斜状态（取 b、c 分量） | 文本定位矩阵，倾斜水印通常 b、c 非零 |
| `g/G/rg/RG/k/K` | 更新颜色状态 | 灰度 1 分量 / RGB 3 分量 / CMYK 4 分量 |
| `sc/SC/scn/SCN` | 更新颜色状态 | 按分量个数推断色彩空间 |
| `Tj/TJ/'/"` | 条件丢弃 | 当前「倾斜且浅色」时整条指令删除，否则保留 |
| 其他 | 原样保留 | BT/ET、图形、图像、路径、字体等 |

> 关键细节：颜色算子本身**总是保留**，只删除文本绘制算子；这样保留的正文文字颜色设置不受影响，
> 页面其他元素（图片、印章、表格线）完全不动。

### 4.2 判定规则

**倾斜**：最近一次 `cm/Tm` 矩阵的 `|b| > tilt_threshold(0.35)` 或 `|c| > 0.35`。

**浅色（近似灰色）**：颜色各分量均大于 `color_threshold(0.2)`，且 `max-min ≤ GRAY_TOLERANCE(0.25)`。

- 灰度空间：单分量 v 满足 `v > 阈值` 即浅（灰度天生等亮）；
- RGB 空间：三个分量都 > 阈值 且 `max(r,g,b) - min(r,g,b) ≤ 0.25`；
- CMYK 空间：先按 `r=1-min(1,c+k)` 等公式转 RGB，再按 RGB 规则判定。

**删除条件**：`tilted AND light`。两条同时满足才删除，任一不满足即保留。

### 4.3 与参考实现的差异（重要）

参考实现只判断「任一分量 > 阈值」即视作浅色，导致**红色斜置文字**（例如发票上的红色监制章文字、
旋转的红色盖章文字）被当成水印删除。本实现增加「近似灰色」约束，要求分量差不超过 0.25，
既保留了水印（浅灰）的识别能力，又避免误删彩色斜排文字。
真实样本中铁路电子发票、抄告单均为「删除 0 处」，见 [test-plan 6.3](test-plan.md#63-真实样本回归)。

### 4.4 Form XObject 递归

- 从页面资源 `XObject` 中筛出 `Subtype=Form` 的对象，解析其内容流后同规则过滤；
- 递归进入该对象的资源继续展开，最大深度 `MAX_XOBJECT_DEPTH=6`；
- 用 `(objgen, objnum)` 去重，同一对象被多页共享时只处理一次；
- 可通过 `process_xobjects=False` 关闭（界面勾选项「同时处理嵌入的 Form XObject 水印」）。

### 4.5 写回与压缩

1. 用 `pdf.save(tmp_path)` 写临时文件，交由 pikepdf 统一 Flate 压缩；
2. 复制源文件权限位（`stat & 0o777`）到临时文件；
3. `os.replace` 原子替换；
4. 失败时删除临时文件并返回 `failed`，源文件不受影响。

> 不直接改写内存中的页面对象流：pikepdf 的解析器对已修改对象的流保持引用，
> 采用「重新写出一份文件再替换」更稳妥，也保证输出可被其他阅读器正常打开。

## 5. 数据与存储

### 5.1 应用数据目录

| 平台 | 路径 |
| --- | --- |
| Windows | `%LOCALAPPDATA%\WatermarkRemover` |
| macOS | `~/Library/Application Support/WatermarkRemover` |
| Linux | `\${XDG_DATA_HOME:-~/.local/share}/watermark-remover` |

目录结构：`settings.json`、`logs/app.log（及 app.log.1…）`、`temp/`。

### 5.2 settings.json

原子写入（临时文件 + `os.replace`），UTF-8、缩进 2、非 ASCII 原样保存。字段与默认值见
[API 3.3](api.md#34-settings)。读取时把所有非法值归一化，不抛异常。

### 5.3 日志

- 文件：`logs/app.log`，单文件 20MB，备份 5 份（共 6 个文件），保留 14 天；
- 格式：`%(asctime)s %(levelname)s %(name)s: %(message)s`；
- 内容：文件级操作、批量汇总、异常堆栈；**不记录文档正文内容**。

## 6. 线程模型

- 主线程：Qt 事件循环、界面更新；
- 工作线程：`QThread` 子类 `WatermarkWorker`，run() 内执行 `BatchRunner.run`；
- 通信：`Signal(str, object)`（`notify`）跨线程投递事件，主线程 `_on_worker_event` 更新界面；
- 取消：`threading.Event` 由主线程置位，工作线程在页边界轮询；
- 约束：界面组件只在主线程访问；工作线程不得直接修改控件；`remove_watermark` 不回调 Qt。

## 7. 错误处理策略

| 场景 | 处理 | 状态/提示 |
| --- | --- | --- |
| 源文件不存在 | 立即返回失败 | `failed`「文件不存在: …」 |
| PDF 加密且无密码 | `PasswordError` 捕获 | `failed`「PDF 已加密，需要密码」 |
| 密码错误 | 同上 | 同上 |
| PDF 结构损坏 | 打开异常捕获 | `failed`「无法打开 PDF: …」 |
| 单页解析异常 | 记录堆栈，跳过该内容流 | 继续其余页面 |
| 输出目录不可写 | 保存失败 | `failed`「保存失败: …」+ 清理临时文件 |
| 目标与源相同但未开覆盖 | 前置校验 | `failed`「未覆盖模式时输出路径不能与源文件相同」 |
| 批量中单文件异常 | try/except 包装 | 该文件 `failed`，其余继续 |
| 回调函数异常 | `_emit` 内捕获 | 仅记录 debug 日志 |
| 设置文件损坏 | 回落默认值 | 静默恢复 |

界面层对 `failed` 状态显示为红色并保留原因文本；「打开输出目录」对失败文件不可用。

## 8. 性能分析

- **时间复杂度**：单页处理与内容流指令数线性相关；XObject 按对象去重，避免共享模板重复解析；
- **空间**：文件级处理（一个 PDF 处理完即释放），内存与单个文档页数相关；
- **I/O**：每个文件一次读 + 一次写；写路径与源目录同盘，`os.replace` 为同一文件系统的原子重命名；
- **界面**：事件按「每页」节流（不是每指令），100 页样本更新约 100 次，主线程无压力；
- **实测**：8 页 OA 样本（含 XObject）单文件 < 1 秒；批量压测见 [test-plan 6.2](test-plan.md#62-性能记录)（本次发布未做 100 文件整批压测）。

## 9. 安全与隐私

1. 全程本地处理，运行期无网络请求（见 NFR-02/06）；
2. 默认不覆盖源文件；覆盖模式需在界面二次确认；
3. 原子写回保证断电/崩溃不损坏源文件；
4. 日志不包含文档正文、密码以掩码输入且不写日志；
5. 临时文件命名为 `.<目标名>.xxxx.part`，权限继承后由清理任务回收；
6. 打包产物不包含调试符号、测试用例与文档（spec 中 `EXCLUDES`）。

## 10. 可扩展性

| 扩展点 | 方式 |
| --- | --- |
| 支持新颜色空间 | 扩展 `_light_from_operands` 与 `COLOR_OPERATORS` |
| 支持图片型水印 | 在 `watermark.py` 增加图像层检测，不改动批量与界面 |
| 增加输出格式/命名策略 | 扩展 `BatchOptions.target_for` 与 `build_output_name` |
| 增加事件消费者 | `BatchRunner.run(on_event=...)` 可接任意回调（CLI、插件、测试） |
| 界面换肤 | 修改 `theme.py` 样式表，不动业务代码 |

## 11. 设计决策记录（ADR）

| 编号 | 决策 | 备选方案 | 理由 | 状态 |
| --- | --- | --- | --- | --- |
| ADR-01 | PDF 处理采用 pikepdf | pypdf、PyMuPDF、Ghostscript | pikepdf 基于 QPDF，能精确解析/重写内容流并保留对象结构；无 GPL 传染；可打包 | 采纳 |
| ADR-02 | 用「同目录临时文件 + os.replace」写回 | 直接写目标文件 | 目标与临时文件同盘，原子替换；失败不破坏原文件 | 采纳 |
| ADR-03 | 删除文本算子而非重绘页面 | 删内容层/遮罩/转图片 | 保证正文、图片、字体、检索能力不变，体积几乎不变 | 采纳 |
| ADR-04 | 增加「近似灰色」约束 | 仅用「任一分量 > 阈值」 | 防止误删红色斜置章文字；真实样本验证 | 采纳 |
| ADR-05 | 核心层不依赖 Qt | 将逻辑写在窗口类中 | 便于 CLI、测试、复用；界面可替换 | 采纳 |
| ADR-06 | 事件协议驱动批量 | 直接返回列表 | 界面/CLI 共用；回调异常隔离 | 采纳 |
| ADR-07 | PyInstaller 打包（单文件 / 目录式双模式，由 `WR_ONEDIR` 切换） | 仅单文件；仅目录式 | 用户免装 Python；单文件便于拷贝，目录式启动零解压、不写 `/tmp` | 采纳 |
| ADR-08 | 使用 PySide6-Essentials | PyQt5/6、Tkinter | LGPL、体积小于完整 PySide6；打包裁剪容易 | 采纳 |
| ADR-09 | 安装不写自启动项 | 写入 autostart | 用户要求「不自启」；避免影响开机体验 | 采纳 |
| ADR-10 | 应用名与数据目录统一为 `watermark-remover` | 沿用内部机构名 | 通用工具定位，去除特定机构标识；升级路径清晰 | 采纳 |
| ADR-11 | Linux deb 采用目录式（onedir）安装 | 单文件 exe 放进 deb | 单文件每次启动把 152 MB 运行时解压到 `/tmp/_MEI*`，启动慢且强杀会残留；目录式直接放 `/opt/watermark-remover/`，启动约 0.25 秒、零解压 | 采纳（用户 m01011 决定） |

## 12. 设计约束与待改进项

- PyInstaller **单文件**模式首次启动需解压到临时目录（冷启动约 1–3 秒，异常退出可能残留 `_MEI`），因此 Linux deb 改为**目录式**：启动零解压、`/tmp` 不留痕，代价是安装占用约 153 MB（详见 ADR-11）；
- 倾斜判定依赖最近一次矩阵，对「先 `cm` 后 `Tm` 叠加」的罕见写法可能偏差（真实样本未出现）；
- 暂不支持图片型水印；
- Windows 便携包未签名，可能触发 SmartScreen 提示（已在用户手册说明）。