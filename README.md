<div align="center">
  <img src="docs/assets/excelpilot-hero.webp" alt="ExcelPilot AI — Your data. Your AI. Your workspace." width="100%">

# ExcelPilot AI

**Your local-first AI spreadsheet and scientific analysis workspace.**

面向科研与日常数据分析的本地 AI 电子表格工作区

[![Release](https://img.shields.io/github/v/release/Minjunhoo2001/ExcelPilot-AI?style=flat-square&color=176B56&label=release)](https://github.com/Minjunhoo2001/ExcelPilot-AI/releases/latest)
[![License](https://img.shields.io/badge/license-MIT-176B56?style=flat-square)](LICENSE)
[![Windows](https://img.shields.io/badge/platform-Windows-0078D4?style=flat-square)](https://github.com/Minjunhoo2001/ExcelPilot-AI/releases/latest)
[![Backend tests](https://img.shields.io/badge/backend%20tests-136%20passed-176B56?style=flat-square)](TEST_REPORT.md)
[![Local AI](https://img.shields.io/badge/AI-local%20%2F%20Ollama-176B56?style=flat-square)](#local-ai-optional)

[![Download Windows ZIP](https://img.shields.io/badge/Download%20v1.0.0-Windows%20ZIP-176B56?style=for-the-badge&logo=github&logoColor=white)](https://github.com/Minjunhoo2001/ExcelPilot-AI/releases/download/v1.0.0/ExcelPilot-AI-v1.0.0.zip)

[简体中文](README.zh-CN.md) · [Quick start](#quick-start) · [Features](#what-you-can-do) · [Docs](docs/USER_GUIDE.zh-CN.md) · [Releases](https://github.com/Minjunhoo2001/ExcelPilot-AI/releases)

</div>

---

## From a spreadsheet to a research workflow

ExcelPilot AI combines a familiar spreadsheet workspace, a natural-language AI assistant and a deterministic Python statistics engine. Import a workbook, describe what you want to do, preview the proposed operations, and confirm to write results to the workbook.

**The model plans; Python calculates; you stay in control.** Routine operations work without a language model, a cloud API or model training.

<div align="center">
  <img src="docs/assets/research-results.png" alt="Actual outputs on the built-in synthetic cohort: ROC AUC 0.644, Kaplan–Meier curves and Logistic regression forest plot" width="100%">
  <br>
  <sub>Actual statistical output from the built-in synthetic cohort (240 records), rendered for this README. Not clinical findings or a UI screenshot.</sub>
</div>

## What you can do

<table>
<tr>
<td width="50%" valign="top">

### 📊 Spreadsheet workspace
- Open XLSX / CSV and edit cells
- Multi-sheet workbooks, formulas and XLSX export
- Local project autosave and revision history
- Restore historical copies without overwriting originals

</td>
<td width="50%" valign="top">

### ✨ AI assistant
- Generate, fill and explain formulas
- Natural-language follow-up instructions
- Rule-first routing with optional local Ollama
- Preview multi-step workflows before applying changes

</td>
</tr>
<tr>
<td valign="top">

### 🧹 Data preparation
- Detect and handle missing values
- Deduplicate, sort and standardize data
- Filter samples into **separate result sheets**
- Group and summarize records

</td>
<td valign="top">

### 🔬 Research analytics
- Descriptive statistics, Table 1, hypothesis tests
- Pearson / Spearman correlations
- Linear, Logistic and Cox regression
- ROC / AUC, DeLong CI, Kaplan–Meier and Log-rank

</td>
</tr>
</table>

### Evidence-linked reports

Generate a research report from the confirmed workflow, with methods, calculated results, figures and traceable evidence. Export HTML, Markdown and JSON; export the full statistical tables to XLSX. The local AI can organize existing evidence without generating new numerical results.

## Try it with natural language

| Example instruction | Result |
|---|---|
| `计算 E2:E7 的总收入，写入 E9` | Preview and insert a SUM formula |
| `筛选销量大于 100 的记录` | Show matching rows in a separate sheet |
| `筛选 age 大于 40 岁的样本，按 disease 分组统计` | Preview a multi-step data workflow |
| `生成科研报告` | Build a report from confirmed research results |

The application includes sales and synthetic research examples. Its interface and built-in deterministic natural-language rules are primarily Chinese. English and more complex language handling depend on the optional local model and tool parameters.

## Quick start

**Windows · Python 3.11 or 3.12 · no model training required**

1. [Download ExcelPilot-AI-v1.0.0.zip](https://github.com/Minjunhoo2001/ExcelPilot-AI/releases/download/v1.0.0/ExcelPilot-AI-v1.0.0.zip) and extract to a writable folder (for example, `D:\LLM\ExcelPilot-AI`).
2. Install Python 3.11 or 3.12, with the Python launcher or Python on PATH.
3. Double-click **Install.cmd** once. It installs dependencies in an isolated virtual environment and runs the tests.
4. Double-click **Start.cmd**. The application opens in your browser on a local port (8765–8795).

The prebuilt ZIP ships with the frontend, so Node.js and Microsoft Excel are not required. Installing Python dependencies needs internet access.

<details>
<summary><b>Install from source instead</b></summary>

The GitHub automatic source archive and clone do not include the built frontend. Install Node.js 22 LTS or newer and Python first.

```powershell
git clone https://github.com/Minjunhoo2001/ExcelPilot-AI.git
cd ExcelPilot-AI
.\Install.cmd
.\Start.cmd
```

Or run the PowerShell scripts directly:

```powershell
powershell -NoProfile -ExecutionPolicy Bypass -File .\Install.ps1
powershell -NoProfile -ExecutionPolicy Bypass -File .\Start.ps1
```

For a local Windows standalone-directory build, use `Build-EXE.cmd`. The build recipe is included; the release does **not** ship a verified standalone EXE. Keep the entire output directory together and test it on the target machine.

</details>

### Local AI (optional)

Install and start Ollama, then run:

```powershell
ollama pull qwen3:4b
```

The rule-first spreadsheet tools and statistics engine also work without Ollama, a model, a dedicated GPU or an API key.

## How it works

```mermaid
flowchart TD
    A["Human instruction + workbook"] --> B["React · TypeScript · Univer"]
    B --> C["FastAPI · local loopback"]
    C --> D["Rule-first assistant / Agent"]
    D -. optional .-> E["Ollama · local LLM"]
    D --> F["Validated Python tools"]
    F --> G["Preview · confirm · result sheets"]
    G --> B
    F --> H["Research report & figures"]
    C --> I[("SQLite snapshots")]
    classDef core fill:#176b56,stroke:#176b56,color:#fff
    classDef tool fill:#e5f2ec,stroke:#7baf9d,color:#143d35
    class D,F core
    class E,G,H,I tool
```

<div align="center">

![React](https://img.shields.io/badge/React-182C32?style=flat-square&logo=react&logoColor=61DAFB)
![TypeScript](https://img.shields.io/badge/TypeScript-3178C6?style=flat-square&logo=typescript&logoColor=white)
![Univer](https://img.shields.io/badge/Univer-spreadsheet-176B56?style=flat-square)
![FastAPI](https://img.shields.io/badge/FastAPI-009688?style=flat-square&logo=fastapi&logoColor=white)
![Python](https://img.shields.io/badge/Python-3776AB?style=flat-square&logo=python&logoColor=white)
![SciPy](https://img.shields.io/badge/SciPy-4051B5?style=flat-square&logo=scipy&logoColor=white)
![SQLite](https://img.shields.io/badge/SQLite-003B57?style=flat-square&logo=sqlite&logoColor=white)

</div>

## Project status

| Check | v1.0.0 |
|---|---|
| Backend unit and API tests | 136 passed |
| TypeScript / Vite production build | Passed |
| Linux launcher health check | Passed |
| Browser end-to-end | RC2 passed; final recheck blocked by missing Chromium |
| Windows EXE / actual Ollama inference | Not independently validated |

See [test report](TEST_REPORT.md) for scope, results and known gaps.

<details>
<summary><b>Data handling and limitations</b></summary>

- Local server listens on loopback only; default Ollama requests are local. Do not expose the service to the public internet.
- Imported workbooks are not automatically overwritten. Confirmed edits are saved as local project snapshots; XLSX exports are new copies. Back up original files and project data.
- Import limit: 20 MB, 50 sheets, 20,000 rows and 512 columns; analysis selections up to 200,000 cells. Some advanced Excel formatting, rich text, macros, charts and formulas are not fully round-tripped.
- Complex instructions may need clarification or unsupported tasks must be split. Reports and statistical model assumptions require researcher review. This is not a validated clinical device.
- Browser and hardware performance varies; actual Windows/RTX 4050 and Qwen inference need independent verification. Conversation history and report previews do not persist across sessions.

</details>

<details>
<summary><b>Development and testing</b></summary>

```bash
python -m pip install -r backend/requirements.txt
python -m unittest discover -s backend/tests -v
cd frontend
npm ci
npm run build
```

Local entry point: `python desktop.py` (from the repository root). Browser smoke tests and synthetic data are available under `tools/` and `backend/tests/`. The README research figure can be regenerated with `python -m tools.render_readme_figures` after installing optional Matplotlib.

</details>

## Documentation

- [Detailed user guide (中文)](docs/USER_GUIDE.zh-CN.md)
- [Changelog](CHANGELOG.md) · [Release notes](RELEASE_NOTES.md) · [Test report](TEST_REPORT.md)
- [Issue tracker](https://github.com/Minjunhoo2001/ExcelPilot-AI/issues)

---

<div align="center">

**Designed by [Minjunhoo](https://github.com/Minjunhoo2001)**

Made for researchers, analysts and anyone who works with data.

[MIT License](LICENSE) · [Third-party notices](THIRD_PARTY_NOTICES.txt)

</div>
