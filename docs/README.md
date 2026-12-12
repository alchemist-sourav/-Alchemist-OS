# Alchemist OS documentation

This folder contains the current technical reconstruction and earlier project records.

## Current technical reference

Use these documents as the primary reference for understanding the current repository:

| Order | Document | Purpose |
|---:|---|---|
| 1 | [Repository map](01_REPOSITORY_MAP.md) | Folder and file inventory |
| 2 | [System architecture](02_SYSTEM_ARCHITECTURE.md) | Components and architecture flows |
| 3 | [Codebase walkthrough](03_CODEBASE_WALKTHROUGH.md) | File-by-file implementation notes |
| 4 | [Voice and AI pipeline](04_VOICE_AND_AI_PIPELINE.md) | STT, LLM, TTS and wake-word flow |
| 5 | [Database audit](05_DATABASE_AUDIT.md) | SQLite schema and memory |
| 6 | [Functionality gap analysis](06_FUNCTIONALITY_GAP_ANALYSIS.md) | Implemented, partial and missing functionality |
| 7 | [Setup guide](07_SETUP_GUIDE.md) | Local environment and startup |
| 8 | [Roadmap](08_ROADMAP.md) | Prioritized restart work |
| 9 | [Learning guide](09_LEARNING_GUIDE.md) | Developer onboarding |
| 10 | [Executive report](10_EXECUTIVE_REPORT.md) | High-level audit findings |
| 11 | [Developer briefing](11_DEVELOPER_BRIEFING.md) | Quick reference |

## Historical and supporting documents

- [reports/](reports/) contains earlier RC1, cleanup, security, quality and stability reports. These are historical snapshots; validate every claim against the current source and tests.
- [internal/](internal/) contains internal contributor/agent notes.
- [deployment/](deployment/) contains older deployment notes. Compare them with the current files under `infrastructure/` before using them.

## Which document is authoritative?

The 11 numbered technical-audit documents describe the repository snapshot inspected during the December 2026 reconstruction. The root [README](../README.md) contains the current high-level status and startup guidance. Source code and CI logs take precedence over any documentation when they disagree.

Do not treat historical RC1 test claims as current CI results.
