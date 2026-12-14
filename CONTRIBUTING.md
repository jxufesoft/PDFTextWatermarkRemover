# 贡献指南

感谢参与改进 PDF通用文字水印去除工具。本文说明如何搭建环境、编写代码与测试、提交变更。

## 1. 开发环境

```bash
python3 -m venv .venv
. .venv/bin/activate
pip install -r requirements.txt -r requirements-dev.txt
python main.py
```

- Python 3.8+（运行时依赖锁定在支持 3.8 的版本，见 [构建文档](docs/build.md#1-环境与依赖)）；
- 麒麟等 KySec 系统请在 `/run/user/<uid>/` 下执行脚本（见构建文档 2.3）；
- 可以先阅读 [设计文档](docs/design.md) 与 [API 文档](docs/api.md) 了解结构。

## 2. 代码规范

- 遵循 PEP 8；模块、类、函数保持职责单一；
- `app/core/` 不导入任何 UI 模块（保持 CLI 与测试可复用）；
- 不用裸 `except:`；对外错误统一转换为 `RemoveResult(status=failed, message=…)` 而不是抛异常；
- 新增/修改用户可见文案时同步中英文标点与现有风格（界面以「」和中文顿号为主）；
- 注释解释「为什么」，不复述代码。

## 3. 测试

```bash
pytest -q
```

- 新增功能必须带测试；测试用例编号沿用现有规则：
  `TC-W-*`（watermark）、`TC-P-*`（paths）、`TC-S-*`（settings）、
  `TC-B-*`（batch）、`TC-C-*`（cli），手工/系统用例用 `TC-M-*`；
- 夹具优先用 `tests/conftest.py` 中 pikepdf 合成的 PDF，避免提交真实公文；
- 涉及删除判定的改动，需在 PR 说明中给出真实样本的回归结果（删除数 / 正文数 / gs 校验）。

## 4. 提交与分支

- 分支：`feat/<简述>`、`fix/<简述>`、`docs/<简述>`；
- 提交信息：`类型(范围): 简述`，类型取 feat / fix / docs / test / build / refactor / chore；
  例：`fix(core): 修正十六进制字符串导致的水印误判`；
- 一个提交只做一件事；避免纯格式化的巨型 diff。

## 5. 提交前检查单

1. `pytest -q` 全通过；
2. 用真实样本做一次冒烟（至少一个 OA 公文 + 一个无水印对照）；
3. 涉及打包的改动，按 [构建文档](docs/build.md) 4.3 冒烟冻结产物；
4. 更新受影响的文档：requirements / design / api / test-plan / user-manual / CHANGELOG；
5. 不提交 `build/`、`dist/`、`.venv/`、`__pycache__/` 等生成物（见 `.gitignore`）。

## 6. 报告问题

请提供：版本（`--version`）、系统与平台、复现步骤、期望与实际，
以及 `logs/app.log` 的相关片段（注意去除敏感内容）。
若涉及误删/漏删，请附上能复现的最小 PDF 或其特征描述（页数、水印颜色、倾斜角度、是否在页眉/页脚）。
