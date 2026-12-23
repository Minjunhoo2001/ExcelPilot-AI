# ExcelPilot AI v1.0.0 — First public release

ExcelPilot AI is a local-first AI spreadsheet workspace for everyday data processing and scientific/statistical research, with a unified Chinese-language assistant and professional analytical panels.

## Highlights / 功能亮点

- XLSX and CSV import, spreadsheet editing, multiple sheets, formulas and XLSX export.
- Natural-language formula generation, explanation and follow-up instructions; common operations work without a model.
- Data cleaning, numeric/string filtering, sorting, deduplication and multi-step Agent workflow previews. Filtered records and analytical results are written to separate sheets after confirmation.
- Descriptive statistics, correlations, regression, Table 1, Kaplan–Meier survival analysis, ROC evaluation with confidence intervals and downloadable figures.
- Evidence-linked research reports exported as HTML, Markdown and JSON.
- Local project storage, autosave, revision history, restored copies and conflict checks.
- Optional local Ollama integration (e.g. qwen3:4b); no model training required.

## Installation / 安装

Download `ExcelPilot-AI-v1.0.0.zip`, extract it, enter the `ExcelPilot-AI` folder on Windows, run `Install.cmd` once, then `Start.cmd`. Python 3.11/3.12 is recommended; the prebuilt frontend is included in this distribution. For source development, install Node.js 22 and follow the README.

This release is a source/prebuilt-frontend package, **not a verified standalone Windows EXE**. Build-EXE scripts are included for local testing.

## Validation / 验证

136 backend tests pass; TypeScript and Vite production build pass. See TEST_REPORT.md for browser checks and prior release-candidate regressions. Windows/RTX 4050 hardware and real Ollama inference have not been independently tested in the development environment. Advanced Excel objects may not fully round-trip; verify research results and maintain backups.

## License / 许可证

MIT for project source. Third-party components retain their respective licenses. Designed by Minjunhoo.
