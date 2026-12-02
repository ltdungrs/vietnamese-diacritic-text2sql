UPDATE 2026-12-02 (PREREG D24, user decision option A) - supersedes the two-rater design described below.
Only one human rater exists: the user (sole rater). The second rater is replaced by the automatic sqlglot class (D22(a)), so the statistic
is a VALIDATION OF THE H6 AUTOMATIC CLASSIFIER, NOT inter-rater reliability. Metric ids: h6_classifier_agreement_kappa (+ _ci_lo/_ci_hi)
and h6_classifier_agreement_pct (raw agreement %), PENDING-HUMAN until labelled.
- make_annotation_file.py  builds private/annotation_user.csv (call_id, question as given to the model, predicted_sql, gold_sql,
                           schema_excerpt, EMPTY user_class, EMPTY user_note; automatic class NOT included). private/ is gitignored
                           (dataset text + model generations, licence unclear); only annotation_user.csv.sha256 (as generated) is committed.
- private/HUONG_DAN_GAN_NHAN.md  labelling instructions in Vietnamese (class definitions, schema-first precedence, blinding) - committed.
- kappa_compute.py         user_class vs hidden auto_class (03_derived/h6_manual_audit_sample.csv): Cohen's kappa + item-bootstrap 95% CI,
                           raw agreement, 4x4 confusion matrix -> h6_classifier_agreement.json. Refuses while any user_class is empty/invalid.
                           usage: D:16_toolsenv_prompts\Scripts\python.exe -I kappa_compute.py privatennotation_user.csv
- annotation_template.csv  (rater1/rater2 columns) is OBSOLETE under D24; kept unchanged for history, not used.

F16 H6 manual error audit - PREPARATION ONLY (annotation is human work, user-held; no label in this folder is machine-made)
Pre-registration: admission round 1 §5.4 (200 random errors, two authors, Cohen's kappa), round 2 R.5; sampling = A-H6-5, frozen in PREREG D22(a).

Files
- sample_200.py            reproduces the 200 call_ids (seed 20261128, pooled E1 errors of M1-M4) from released EX flags; asserts equality
                           with 03_derived/h6_manual_audit_sample.csv; writes sample_200_call_ids.txt and (only if absent) annotation_template.csv.
- sample_200_call_ids.txt  the 200 call_ids, text-free, BLIND (no automatic class).
- annotation_template.csv  columns call_id, rater1_class, rater2_class, notes. Raters fill rater1_class / rater2_class independently.
- kappa_compute.py         unweighted Cohen's kappa + item-bootstrap 95% CI. Tested on SYNTHETIC fixtures only (--selftest,
                           kappa_selftest_stdout.txt). It refuses to run until every row has a valid label from both raters.

What to look at for each call_id (local only; SQL text is gitignored, never commit it):
the predicted SQL in evidence/grid/gen_text/g4p_gen_<model>.jsonl (field "sql", matched on call_id) and the gold SQL
(MultiSpider-vi dev item idx = the number after "T1" in the call_id). Every sampled call is an F0, OFULL (fully diacritic-stripped question)
prediction that is wrong (EX=0) on an item the same model answered correctly at O0.

BLINDING: do not open 03_derived/h6_manual_audit_sample.csv (column auto_class) or analyze_extra.json before both raters are done.
Raters label independently; do not discuss items until both columns are complete. Disagreements are NOT overwritten; write remarks in notes.

Classes (exactly one per row; same definitions as the automatic rules, A-H6-2 / A-H6-4 / round 1 §5.4)
- schema      the prediction uses a different set of tables or a different set of columns than the gold query
              (wrong table, wrong column, missing or extra table/column; JOIN to the wrong table counts here).
- value       tables and columns are the same as gold, but the literal values differ (string or number constants in WHERE/HAVING/LIMIT etc.,
              e.g. a wrong or mis-spelled value, a value copied without its diacritics, a wrong number).
- structure   tables, columns and literals all match gold, but the query shape is wrong (aggregation, GROUP BY, ORDER BY direction,
              nesting, set operation, DISTINCT, join condition, comparison operator).
- unparsable  the prediction is empty or is not a parseable SQLite query.
Precedence when several apply: schema > value > structure (as the automatic rules). Note any doubt in notes.

After both columns are filled:  D:\f16_tools\venv_prompts\Scripts\python.exe -I kappa_compute.py annotation_template.csv
