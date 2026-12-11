
```
rag-negatives-fastapi
├─ AGENTS.md
├─ audit_test_dataset.py
├─ config.yaml
├─ copy_files.py
├─ data
│  ├─ chunks.jsonl
│  ├─ cleaned
│  │  ├─ fastapi
│  │  │  ├─ advanced
│  │  │  │  ├─ additional-responses.txt
│  │  │  │  ├─ additional-status-codes.txt
│  │  │  │  ├─ advanced-dependencies.txt
│  │  │  │  ├─ advanced-python-types.txt
│  │  │  │  ├─ async-tests.txt
│  │  │  │  ├─ behind-a-proxy.txt
│  │  │  │  ├─ custom-response.txt
│  │  │  │  ├─ dataclasses.txt
│  │  │  │  ├─ events.txt
│  │  │  │  ├─ generate-clients.txt
│  │  │  │  ├─ index.txt
│  │  │  │  ├─ json-base64-bytes.txt
│  │  │  │  ├─ middleware.txt
│  │  │  │  ├─ openapi-callbacks.txt
│  │  │  │  ├─ openapi-webhooks.txt
│  │  │  │  ├─ opentelemetry.txt
│  │  │  │  ├─ path-operation-advanced-configuration.txt
│  │  │  │  ├─ request-body-limits.txt
│  │  │  │  ├─ response-change-status-code.txt
│  │  │  │  ├─ response-cookies.txt
│  │  │  │  ├─ response-directly.txt
│  │  │  │  ├─ response-headers.txt
│  │  │  │  ├─ security
│  │  │  │  │  ├─ http-basic-auth.txt
│  │  │  │  │  ├─ index.txt
│  │  │  │  │  └─ oauth2-scopes.txt
│  │  │  │  ├─ settings.txt
│  │  │  │  ├─ stream-data.txt
│  │  │  │  ├─ sub-applications.txt
│  │  │  │  ├─ templates.txt
│  │  │  │  ├─ testing-dependencies.txt
│  │  │  │  ├─ testing-events.txt
│  │  │  │  ├─ testing-websockets.txt
│  │  │  │  ├─ using-request-directly.txt
│  │  │  │  ├─ websockets.txt
│  │  │  │  └─ wsgi.txt
│  │  │  ├─ agent-banner.txt
│  │  │  ├─ ai-development.txt
│  │  │  ├─ alternatives.txt
│  │  │  ├─ async.txt
│  │  │  ├─ benchmarks.txt
│  │  │  ├─ contributing.txt
│  │  │  ├─ editor-support.txt
│  │  │  ├─ environment-variables.txt
│  │  │  ├─ external-links.txt
│  │  │  ├─ fastapi-cli.txt
│  │  │  ├─ fastapi-people.txt
│  │  │  ├─ features.txt
│  │  │  ├─ help-fastapi.txt
│  │  │  ├─ history-design-future.txt
│  │  │  ├─ how-to
│  │  │  │  ├─ authentication-error-status-code.txt
│  │  │  │  ├─ conditional-openapi.txt
│  │  │  │  ├─ configure-swagger-ui.txt
│  │  │  │  ├─ custom-docs-ui-assets.txt
│  │  │  │  ├─ custom-request-and-route.txt
│  │  │  │  ├─ extending-openapi.txt
│  │  │  │  ├─ general.txt
│  │  │  │  ├─ graphql.txt
│  │  │  │  ├─ index.txt
│  │  │  │  ├─ migrate-from-pydantic-v1-to-pydantic-v2.txt
│  │  │  │  ├─ separate-openapi-schemas.txt
│  │  │  │  └─ testing-database.txt
│  │  │  ├─ index.txt
│  │  │  ├─ management.txt
│  │  │  ├─ newsletter.txt
│  │  │  ├─ project-generation.txt
│  │  │  ├─ python-types.txt
│  │  │  ├─ reference
│  │  │  │  ├─ apirouter.txt
│  │  │  │  ├─ background.txt
│  │  │  │  ├─ dependencies.txt
│  │  │  │  ├─ encoders.txt
│  │  │  │  ├─ exceptions.txt
│  │  │  │  ├─ fastapi.txt
│  │  │  │  ├─ httpconnection.txt
│  │  │  │  ├─ index.txt
│  │  │  │  ├─ middleware.txt
│  │  │  │  ├─ openapi
│  │  │  │  │  ├─ docs.txt
│  │  │  │  │  ├─ index.txt
│  │  │  │  │  └─ models.txt
│  │  │  │  ├─ parameters.txt
│  │  │  │  ├─ request.txt
│  │  │  │  ├─ response.txt
│  │  │  │  ├─ responses.txt
│  │  │  │  ├─ security
│  │  │  │  │  └─ index.txt
│  │  │  │  ├─ sse.txt
│  │  │  │  ├─ staticfiles.txt
│  │  │  │  ├─ status.txt
│  │  │  │  ├─ templating.txt
│  │  │  │  ├─ testclient.txt
│  │  │  │  ├─ uploadfile.txt
│  │  │  │  └─ websockets.txt
│  │  │  ├─ release-notes.txt
│  │  │  ├─ translation-banner.txt
│  │  │  ├─ translations.txt
│  │  │  ├─ tutorial
│  │  │  │  ├─ background-tasks.txt
│  │  │  │  ├─ bigger-applications.txt
│  │  │  │  ├─ body-fields.txt
│  │  │  │  ├─ body-multiple-params.txt
│  │  │  │  ├─ body-nested-models.txt
│  │  │  │  ├─ body-updates.txt
│  │  │  │  ├─ body.txt
│  │  │  │  ├─ cookie-param-models.txt
│  │  │  │  ├─ cookie-params.txt
│  │  │  │  ├─ cors.txt
│  │  │  │  ├─ debugging.txt
│  │  │  │  ├─ dependencies
│  │  │  │  │  ├─ classes-as-dependencies.txt
│  │  │  │  │  ├─ dependencies-in-path-operation-decorators.txt
│  │  │  │  │  ├─ dependencies-with-yield.txt
│  │  │  │  │  ├─ global-dependencies.txt
│  │  │  │  │  ├─ index.txt
│  │  │  │  │  └─ sub-dependencies.txt
│  │  │  │  ├─ encoder.txt
│  │  │  │  ├─ extra-data-types.txt
│  │  │  │  ├─ extra-models.txt
│  │  │  │  ├─ first-steps.txt
│  │  │  │  ├─ frontend.txt
│  │  │  │  ├─ handling-errors.txt
│  │  │  │  ├─ header-param-models.txt
│  │  │  │  ├─ header-params.txt
│  │  │  │  ├─ index.txt
│  │  │  │  ├─ metadata.txt
│  │  │  │  ├─ middleware.txt
│  │  │  │  ├─ path-operation-configuration.txt
│  │  │  │  ├─ path-params-numeric-validations.txt
│  │  │  │  ├─ path-params.txt
│  │  │  │  ├─ query-param-models.txt
│  │  │  │  ├─ query-params-str-validations.txt
│  │  │  │  ├─ query-params.txt
│  │  │  │  ├─ request-files.txt
│  │  │  │  ├─ request-form-models.txt
│  │  │  │  ├─ request-forms-and-files.txt
│  │  │  │  ├─ request-forms.txt
│  │  │  │  ├─ response-model.txt
│  │  │  │  ├─ response-status-code.txt
│  │  │  │  ├─ schema-extra-example.txt
│  │  │  │  ├─ security
│  │  │  │  │  ├─ first-steps.txt
│  │  │  │  │  ├─ get-current-user.txt
│  │  │  │  │  ├─ index.txt
│  │  │  │  │  ├─ oauth2-jwt.txt
│  │  │  │  │  └─ simple-oauth2.txt
│  │  │  │  ├─ server-sent-events.txt
│  │  │  │  ├─ sql-databases.txt
│  │  │  │  ├─ static-files.txt
│  │  │  │  ├─ stream-json-lines.txt
│  │  │  │  └─ testing.txt
│  │  │  ├─ virtual-environments.txt
│  │  │  └─ _llm-test.txt
│  │  └─ python
│  │     ├─ classes.txt
│  │     ├─ data_structures.txt
│  │     ├─ exceptions.txt
│  │     ├─ functions.txt
│  │     └─ modules.txt
│  └─ processed
│     ├─ pairs_check_sample.csv
│     ├─ pairs_dropped.csv
│     ├─ pairs_ranks_bge-small.csv
│     ├─ pairs_ranks_e5-small.csv
│     ├─ pairs_raw.jsonl
│     ├─ pairs_train.jsonl
│     ├─ pairs_train_hard.jsonl
│     ├─ test_queries.jsonl
│     ├─ test_queries_candidate57.jsonl
│     └─ test_queries_draft.jsonl
├─ docs
│  ├─ a3_audit_report.md
│  ├─ a3_audit_report_55.md
│  ├─ a3_audit_report_frozen.md
│  ├─ ai_usage.md
│  ├─ audit_refactorisation.md
│  ├─ chunking_report.json
│  ├─ cleaning_report.json
│  ├─ contributions.md
│  ├─ figures
│  │  ├─ dev_accuracy_at_1.png
│  │  ├─ dev_accuracy_at_10.png
│  │  ├─ dev_accuracy_at_5.png
│  │  ├─ dev_mrr_at_10.png
│  │  ├─ dev_ndcg_at_10.png
│  │  ├─ loss_hard.png
│  │  ├─ loss_inbatch.png
│  │  ├─ loss_overlay.png
│  │  └─ training_summary.md
│  ├─ guide_annotation.md
│  ├─ hard_negatives_report.md
│  ├─ hard_negatives_review_sample.jsonl
│  ├─ j2_peer_review_brief.md
│  ├─ j2_peer_review_key.md
│  ├─ j2_peer_review_questions.md
│  ├─ pairs_filter_report.json
│  ├─ Plan_de_projet_RAG.pdf
│  ├─ prompt_generation.md
│  ├─ prompt_test_results.json
│  └─ quality_report.json
├─ notebooks
│  ├─ 00_setup.ipynb
│  ├─ 04_finetune.ipynb
│  └─ 05_test_dataset_and_evaluation.ipynb
├─ outputs
│  ├─ evaluation_preview
│  │  ├─ evaluation_summary.json
│  │  ├─ results_baseline.csv
│  │  ├─ results_hard.csv
│  │  └─ results_inbatch.csv
│  ├─ logs
│  │  ├─ model_hard_run_info.json
│  │  ├─ model_hard_train_log.json
│  │  ├─ model_inbatch_run_info.json
│  │  └─ model_inbatch_train_log.json
│  └─ reports
│     ├─ a3_audit_report.json
│     ├─ a3_audit_report_55.json
│     └─ a3_audit_report_frozen.json
├─ project_tree.md
├─ README.md
├─ requirements.txt
├─ scripts
│  ├─ audit_test_dataset.py
│  ├─ baseline_retrieval.py
│  ├─ build_hard_pairs.py
│  ├─ check_checkpoints.py
│  ├─ clean_docs.py
│  ├─ create_chunks.py
│  ├─ extract_docs.py
│  ├─ filter_pairs.py
│  ├─ generate_notebook_05.py
│  ├─ generate_pairs.py
│  ├─ pipeline.py
│  ├─ plot_curves.py
│  ├─ prepare_j2_review.py
│  ├─ prompt_test.py
│  ├─ quality.py
│  └─ train.py
├─ src
│  ├─ config.py
│  ├─ evaluate.py
│  ├─ hard_negatives.py
│  ├─ metrics.py
│  ├─ retrieval.py
│  ├─ train_data.py
│  └─ __init__.py
└─ tests
   ├─ test_audit_test_dataset.py
   ├─ test_evaluate.py
   └─ test_train_data.py

```