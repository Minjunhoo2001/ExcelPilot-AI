<div align="center">

# ExcelPilot AI

**A local-first AI spreadsheet workspace for research and everyday data analysis.**

**面向科研与日常数据分析的本地 AI 电子表格工作区**

![Version](https://img.shields.io/badge/version-1.0.0-176B56)
![License](https://img.shields.io/badge/license-MIT-176B56)
![Platform](https://img.shields.io/badge/platform-Windows-0078D4)
![Python](https://img.shields.io/badge/Python-3.11%20%7C%203.12-3776AB)
![Frontend](https://img.shields.io/badge/React%20%2B%20TypeScript-Univer-176B56)

[简体中文](README.zh-CN.md) · [Detailed user guide (中文)](docs/USER_GUIDE.zh-CN.md) · [Changelog](CHANGELOG.md) · [Test report](TEST_REPORT.md)

</div>

## Overview

ExcelPilot AI brings spreadsheets, local statistical computation, and a natural-language assistant together in one workspace. Import an Excel or CSV file, edit its sheets, describe a data task in plain language, preview the proposed results, and confirm before committing changes.

The application is designed around reproducible, inspectable results: Python performs the calculations, while the assistant routes requests to bounded tools. It does not execute arbitrary model-generated code.

## Features

| Area | Capabilities |
| --- | --- |
| Spreadsheet | XLSX/CSV import, multiple sheets, cell editing, formulas, and XLSX export |
| AI assistant | Unified chat, rule-first routing, optional local Ollama planning, and confirmation before writes |
| Data cleaning | Missing values, validation, duplicates, filters, sorting, and grouping; results can be shown as separate sheets |
| Research statistics | Descriptive statistics, group comparisons, correlations, Table 1, and supported hypothesis tests |
| Regression and survival | Linear, logistic and Cox regression; ROC/AUC and Kaplan–Meier |
| Reports | Methods, results, charts, HTML/Markdown and structured evidence JSON exports; browser printing to PDF |
| Local projects | Autosave, recent snapshots, independent historical copies and optimistic concurrency checks |

## Quick start — Windows

**Recommended:** download the prepared source-release ZIP from the [v1.0.0 release page](https://github.com/Minjunhoo2001/ExcelPilot-AI/releases/tag/v1.0.0). It includes the frontend build. Extract it to a writable folder, for example `D:\\LLM\\ExcelPilot-AI`.

1. Install Python 3.11 or 3.12, with the Windows Python launcher or Python on PATH.
2. Double-click `Install.cmd` to create an isolated virtual environment, install dependencies and run the tests.
3. Double-click `Start.cmd`. A local browser window opens on an available loopback port (8765–8795).

The setup uses the internet to install dependencies. No Microsoft Excel installation or Node.js is required for the **prebuilt ZIP**. If cloning the repository or downloading GitHub's automatic source archive instead, install Node.js 22 LTS or newer to build the frontend.

For local AI planning, install and start Ollama, then:
```powershell
ollama pull qwen3:4b
```
The deterministic spreadsheet and statistical tools work without Ollama, a model, or a GPU. No model training or API key is required. Optional model performance depends on your hardware and available memory.

### Start from source

```powershell
powershell -NoProfile -ExecutionPolicy Bypass -File .\Install.ps1
powershell -NoProfile -ExecutionPolicy Bypass -File .\Start.ps1
```

To attempt a Windows standalone directory build, use `Build-EXE.cmd` **on Windows**. The EXE build recipe is included, but this release does not claim to ship a tested Windows executable. Keep the entire output directory together and verify it on your target machine.

## Example tasks

Use the built-in sales example or the synthetic research cohort.

- “计算 E2:E7 的总收入，写入 E9” — preview a formula; then confirm.
- “在 A1:E7 中选出销量大于 100 的记录” — create an independent filtered worksheet.
- “筛选 age 大于40岁的样本，按 disease 分组统计” — build a bounded cleaning/analysis workflow.
- Choose the research-cohort example, then “生成科研报告” from confirmed results to produce a report with supporting evidence.

The interface and deterministic natural-language examples are primarily Chinese; English/complex task understanding depends on the local model and tool parameters.

## Architecture

```mermaid
flowchart LR
    User[Human request] --> UI[React + TypeScript + Univer]
    UI --> API[FastAPI on loopback]
    API --> Router[Rule-first tool router]
    Router -. optional planning .-> Ollama[Local Ollama]
    Router --> Compute[Validated Python/OpenPyXL/SciPy tools]
    Compute --> Preview[Preview and confirmation]
    Preview --> UI
    API --> Store[(Local SQLite snapshots)]
```

## Data handling and limitations

- This is a local desktop-style application, not a cloud spreadsheet service. Its server listens on loopback only; default Ollama requests are local. **Do not expose the server to the public internet.**
- Source workbooks are not automatically overwritten. Confirmed local edits are saved to projects; exporting creates a new XLSX. Back up important original files and local project data.
- The supported import limit is 20 MB, 50 sheets, 20,000 rows and 512 columns; analysis selections are limited to 200,000 cells. Some advanced Excel formatting, rich text, macros, charts, and formulas are not fully round-tripped.
- Calculations for research use documented assumptions and explicit parameters. Review data, model fit and interpretation before using results in a publication or decision. The tool is not a validated clinical device.
- Some complex instructions need clarification or are unsupported. Reports require human review; local-model quality and Windows hardware performance may vary.
- See [the test report](TEST_REPORT.md) for the tested Linux/Chromium paths and explicit gaps. The Windows EXE build and real local-model inference were not independently tested in the development environment.

## Development and testing

```bash
python -m pip install -r backend/requirements.txt
python -m unittest discover -s backend/tests -v
cd frontend
npm ci
npm run build
```

Local server entry point: `python desktop.py`. Browser smoke tests and synthetic data are under `tools/` and `backend/tests/`. See the detailed guide for project storage, migration and troubleshooting.

## Author

Designed by **Minjunhoo** — [GitHub: Minjunhoo2001](https://github.com/Minjunhoo2001).

Third-party dependencies retain their own licenses. See [THIRD_PARTY_NOTICES.txt](THIRD_PARTY_NOTICES.txt).

Project source is released under the [MIT License](LICENSE).
