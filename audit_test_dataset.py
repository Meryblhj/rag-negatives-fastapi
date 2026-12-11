        a = normalized_questions[i]
        if not a:
            continue
        for j in range(i + 1, len(queries)):
            b = normalized_questions[j]
            if not b:
                continue
            matched, jac = near_match(a, b, args.near_jaccard)
            if matched:
                id_b = qids[j] or f"row{j + 1}"
                test_near.append((id_a, id_b, jac))
    for item in test_near[:100]:
        print(f"REVIEW {item[0]} vs {item[1]}: content-token Jaccard={item[2]:.3f}")
    if not test_near:
        print("No lexical near-duplicates at configured thresholds (not a semantic guarantee).")
    if len(test_near) > 100:
        print(f"... {len(test_near) - 100} more flagged pairs")

    # Pair-file inspection: continue with available files, but mark the audit incomplete
    # if any required file is missing or malformed.
    print("\n--- TRAINING PAIR CHECKS ---")
    available_pair_files: list[str] = []
    missing_pair_files: list[str] = []
    pair_query_rows: list[tuple[str, str, str]] = []
    test_as_positive: list[tuple[str, str, str]] = []
    test_as_hard_negative: list[tuple[str, str, str]] = []
    unknown_positive_ids: list[tuple[str, str, str]] = []
    unknown_hard_ids: list[tuple[str, str, str]] = []
    pair_row_counts: dict[str, int] = {}

    for filename in PAIR_FILES:
        path = pairs_dir / filename
        rows, pair_errors = read_jsonl(path)
        if pair_errors:
            missing_pair_files.append(filename)
            for error in pair_errors:
                print("INCOMPLETE:", error)
            continue
        if not rows:
            missing_pair_files.append(filename)
            print(f"INCOMPLETE: {path} contains no records")
            continue
        available_pair_files.append(filename)
        pair_row_counts[filename] = len(rows)
        for row_no, row in enumerate(rows, 1):
            pair_id = str(row.get("pair_id", f"row{row_no}"))
            query_text = normalize(row.get("query"))
            if query_text:
                pair_query_rows.append((filename, pair_id, query_text))

            for key in ("positive_id", "positive_chunk_id"):
                for cid in recursive_ids(row.get(key)):
                    if cid in test_ids:
                        test_as_positive.append((filename, pair_id, cid))
                    elif cid not in chunk_by_id:
                        unknown_positive_ids.append((filename, pair_id, cid))

            for key in ("hard_negative_id", "hard_negative_chunk_id"):
                for cid in recursive_ids(row.get(key)):
                    if cid in test_ids:
                        test_as_hard_negative.append((filename, pair_id, cid))
                    elif cid not in chunk_by_id:
                        unknown_hard_ids.append((filename, pair_id, cid))

    print(f"Available pair files: {available_pair_files or 'none'}")
    print(f"Missing/invalid pair files: {missing_pair_files or 'none'}")
    print(f"Pair row counts: {pair_row_counts or 'not available'}")

    exact_matches: list[tuple[str, str, str]] = []
    near_matches: list[tuple[str, str, str, float]] = []
    if pair_query_rows:
        for row_no, row in enumerate(queries, 1):
            qid = str(row.get("query_id", f"row{row_no}"))
            nq = normalize(row.get("query"))
            if not nq:
                continue
            for filename, pair_id, train_query in pair_query_rows:
                if nq == train_query:
                    exact_matches.append((qid, filename, pair_id))
                else:
                    matched, jac = near_match(nq, train_query, args.near_jaccard)
                    if matched:
                        near_matches.append((qid, filename, pair_id, jac))

    print(f"Exact normalized test-vs-training query matches: {exact_matches or 'none'}")
    print("Lexical near-match candidates (human review; not proof of leakage):")
    for item in near_matches[:100]:
        print(f"  {item[0]} vs {item[1]}:{item[2]} content-token Jaccard={item[3]:.3f}")
    if not near_matches:
        print("  none at configured thresholds")
    if len(near_matches) > 100:
        print(f"  ... {len(near_matches) - 100} more flagged pairs")
    print(f"TEST chunks used as training positives: {test_as_positive or 'none'}")
    print(f"TEST chunks used as hard negatives: {test_as_hard_negative or 'none'}")
    print(f"Unknown positive chunk references: {unknown_positive_ids[:50] or 'none'}")
    print(f"Unknown hard-negative chunk references: {unknown_hard_ids[:50] or 'none'}")

    # Explicitly state checks this script cannot prove.
    print("\n--- LIMITATIONS THAT STILL REQUIRE REVIEW ---")
    print("- Content-token overlap does not reliably detect paraphrased/semantic query leakage.")
    print("- This script does not decide whether another corpus chunk is an equally valid gold answer.")
    print("- Review flagged query pairs and inspect plausible alternative passages in the full corpus.")
    print("- A teammate must independently review at least 20 questions before J2.")
    print("- AI-assisted question drafting must be disclosed; do not label all candidates as manually authored unless they were genuinely rewritten/validated by the annotator.")

    # Freeze readiness is intentionally conservative.
    structural_problems = bool(
        len(queries) < args.min_questions
        or missing_query_fields or extra_query_fields or invalid_values
        or duplicate_qids or duplicate_questions or invalid_gold or non_test_gold
        or duplicate_chunk_ids or missing_chunk_fields or invalid_splits
        or test_near
    )
    reference_problems = bool(test_as_positive or test_as_hard_negative or unknown_positive_ids or unknown_hard_ids)
    query_leakage = bool(exact_matches)
    pair_audit_incomplete = bool(missing_pair_files)

    print("\n--- SUMMARY ---")
    if structural_problems or reference_problems or query_leakage or pair_audit_incomplete:
        print("STATUS: NOT READY TO FREEZE J2")
        if structural_problems:
            print("Reason: structural/data-quality issue or within-test lexical duplicate needs resolution.")
        if reference_problems:
            print("Reason: training-pair chunk references require investigation.")
        if query_leakage:
            print("Reason: exact normalized test/training query overlap found.")
        if pair_audit_incomplete:
            print("Reason: one or more required training-pair files were unavailable or invalid.")