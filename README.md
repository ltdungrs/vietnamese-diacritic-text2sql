# Diacritic Omission in Vietnamese Text-to-SQL: An Experiment with Pre-specified Hypotheses on Small Local Language Models and Input Repair Routes

Code, text-free per-item results and analysis outputs for the study
"Diacritic Omission in Vietnamese Text-to-SQL: An Experiment with Pre-specified Hypotheses on Small Local Language Models and Input Repair Routes" (Dung Le Trung, Dat Lam Quoc, Truong Nguyen Xuan, Quang Le Nhut Thanh, Trung Lam Van, Loi Truong Nguyen Thang, 2026; manuscript under review).

## What the study is

An experiment with pre-specified hypotheses on how omitting Vietnamese diacritics (fully or partly) in natural-language
questions affects the execution accuracy of four small open-weight language models run locally (Qwen2.5-Coder-7B-Instruct,
Qwen2.5-7B-Instruct, Qwen3-4B, Phi-4-mini-instruct; 4-bit GGUF through llama.cpp) on the Vietnamese split of MultiSpider
(Spider dev databases), and which input repair routes recover the loss: two dedicated diacritic restorers, same-model
restoration, machine translation to English, and diacritic-folded schema hints.

## Repository layout

- `PREREG_P0a_N3.md`: the pre-specified protocol and its dated deviation log (D1-D24), verbatim.
- `PREREG_HISTORY.md`: commit history of that file (hashes, dates, diffs) and the D1-D24 timeline.
- `evidence/p0a/`, `evidence/p0a_c6/`, `evidence/p0a_c7/`: restorer/MT pilot (P0a) scripts, logs and text-free per-item flags.
- `evidence/p0b/`: generation pilot (P0b): run driver, EX evaluator, self-tests, per-call CSV, per-item flags.
- `evidence/timeline/`: GPU-time ladder computations used to fix the grid size before the grid ran.
- `evidence/grid/`: main grid: manifest (60,980 calls), prompt builders, run driver, per-call CSV (prompt/output/SQL SHA256,
  timings), per-call EX flags, scoring and analysis scripts, model pins (`g4p_pins.json`), SHA256 manifest of the grid.
- `03_derived/`: `metrics.json` (every number in the paper) with `metrics_provenance.json`, tables (`tables/*.tex`),
  figures (`figures/*.png`), the GLMM, sign-flip and test-suite analyses, install logs, hardware logs.
- `05_build/`: manuscript build and gate-check scripts (code only; the manuscript is not included).

## Reproducing

1. Environment: Python 3.12; packages pinned in `evidence/p0a/p0a_venv_pip_freeze.txt` and the install logs
   (`03_derived/INSTALL_LOG.txt`, `03_derived/testsuite/INSTALL_LOG.txt`); llama.cpp official release b12843 (CUDA 12.4
   Windows build). Original hardware: one laptop GPU (GTX 1660 Ti 6 GB), see `03_derived/hw/`.
2. Inputs (not redistributed, see `THIRD_PARTY_NOTICES.md`): MultiSpider from Hugging Face `dreamerdeo/multispider`
   (`dataset/multispider/with_original_value/*_vi.json`); Spider dev databases (official Spider release); the test-suite
   databases (link in the test-suite-sql-eval README); model files listed with their SHA256 in `evidence/grid/g4p_pins.json`
   and `evidence/p0a/p0a_download_stdout.txt`. Scripts use absolute paths on the authors' machine (drive D:); edit the path constants in `evidence/p0a/p0a_common.py` and `evidence/p0b/p0b_common.py`.
3. Order: `evidence/p0a/*` (download, run models, score) -> `evidence/p0a_c7/*` (restorers) -> `evidence/p0b/p0b_run.py`
   and `p0b_analyze.py` (pilot) -> `evidence/grid/g4p_manifest.py`, `g4p_build_prompts.py`, `s2_levels.py`,
   `s2_build_prompts.py`, `s2_restorers.py`, `s2_mt.py` (inputs) -> `g4p_run.py` per model and `g4p_f1a.py` (generation,
   resumable; `run_*.sh` show the invocations) -> `g4p_score.py` (EX) and `03_derived/scripts/testsuite_rescore.py`
   (test-suite accuracy) -> `g4p_analyze.py`, `03_derived/scripts/*.py` (H4 GLMM, sign-flip, bootstrap, tables, figures)
   -> `03_derived/make_metrics.py` (writes `metrics.json`).
4. Check: regenerated prompts and outputs can be compared call by call with the released `prompt_sha256`, `out_sha256`
   and `sql_sha256` columns of `evidence/grid/g4p_calls_*.csv`; the scoring and analysis steps run from the released
   CSV files alone and must reproduce `03_derived/metrics.json`.
5. Integrity: `sha256sum -c SHA256SUMS` (LF line endings are preserved by `.gitattributes`).

## Protocol and deviations

The protocol was committed before any SQL was generated; every later change is a dated entry D1-D24 in
`PREREG_P0a_N3.md`, each committed before the outputs it governs unless its text says otherwise. `PREREG_HISTORY.md`
lists the commit that introduced each entry. The protocol is a repository file, not an entry in a public registry.

## What is not included, and why

No MultiSpider question text, gold SQL, prompt or model generation is included, because the dataset's redistribution
terms are unclear. Model weights and databases are not included. Details and the full per-file licence audit are in
`THIRD_PARTY_NOTICES.md`.

## Citation

```
Dung Le Trung, Dat Lam Quoc, Truong Nguyen Xuan, Quang Le Nhut Thanh, Trung Lam Van, Loi Truong Nguyen Thang. Diacritic Omission in Vietnamese Text-to-SQL: An Experiment with Pre-specified Hypotheses on Small Local Language Models and Input Repair Routes. Manuscript under review, 2026.
Code and data: https://github.com/ltdungrs/vietnamese-diacritic-text2sql (release v1.0.2).
```

## Changes since v1.0.1

- `03_derived/h6_kappa/`: the D24 single-rater validation of the H6 classifier, text-free only: `validate_labels.py` and its stdout
  (call_ids and class counts), `kappa_compute.py` output `h6_classifier_agreement.json` and `kappa_compute_stdout.txt`, and the
  sha256 of the label file. The label file itself (`private/annotation_user_le_trung_dung.csv`) holds MultiSpider question text and
  model SQL, whose redistribution terms are unclear, so it is NOT released; with the data obtained from its sources, the blind file
  can be regenerated by `make_annotation_file.py` (sha256 committed) and the statistic recomputed from any label file.
- `03_derived/metrics.json`: the `h6_classifier_agreement_*` and `h6_val_*` ids, plus ids that define figures more exactly
  (`gpu_hours_f1a`, `calls_f1a`, `calls_timed_grid`, `exstrict_gap_*`, `c8_items_*`); no earlier value changed.
- `evidence/p0a_c7/c7_beam4_*`, `SHA256SUMS_beam4.txt`: the pre-registered D10(iv) beam-4 restoration sensitivity of F1b' (CPU, text-free
  per-item flags and summary; ids `b4_*` in metrics.json).
- `03_derived/scripts/build_tables.py`, `05_build/*`: table notes and manuscript build updates.

## Changes since v1.0.0

- `PREREG_P0a_N3.md`: deviation D24 (logged 2026-12-02, before any human label): the planned two-rater audit of the automatic
  H6 error classes is replaced by a blind single-rater validation of the classifier; no inter-rater reliability is claimed.
- `evidence/p0b/SHA256SUMS_p0b.txt`: re-hashed on the LF bytes that git stores (the v1.0.0 copy hashed CRLF working-copy
  bytes and failed on a clean checkout). The top-level `SHA256SUMS` was already LF-correct in v1.0.0.
- `03_derived/`: deviation table with the D24 row; table notes and build scripts reworded (no number changed).

## Licence

Code and the authors' own result files: MIT (see `LICENSE`). Third-party data, models and tools keep their own
licences (see `THIRD_PARTY_NOTICES.md`).

This repository contains 218 files listed in `SHA256SUMS`.
