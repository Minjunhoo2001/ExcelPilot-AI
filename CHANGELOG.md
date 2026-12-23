# Changelog

## v1.0.0 — Initial public source release

### Highlights

- Unified AI agent with rule-first intent routing and optional local Ollama planning.
- XLSX and CSV import, multiple worksheets, formula editing, and XLSX export.
- Data cleaning, filtering, grouping and independent result worksheets.
- Research-ready statistical tools including Table 1, linear/logistic/Cox regression, ROC/AUC and Kaplan–Meier.
- Evidence-linked reports with charts, HTML/Markdown and JSON export.
- Local project autosave, retained snapshots, restoration as independent copies, and conflict protection.
- Windows source launcher, dependency setup scripts, and optional EXE build recipe.

### Release scope

The public release includes editable source and a prepared frontend ZIP. There are no bundled model weights, API secrets, private project databases, or clinical datasets. Demo datasets are synthetic.

The development tests run on Linux and Chromium. Actual Windows EXE packaging and physical RTX 4050/Qwen3 inference remain user-side verification steps. Research results require review and advanced Excel round-trip compatibility is limited.

### 发布范围

首个公开源码版本，包括统一 AI 对话、电子表格、科研统计、可追溯报告和本地项目管理。预构建前端运行包与源码一并提供，不含已经实机验证的 Windows EXE。详细限制见 README 和测试报告。
