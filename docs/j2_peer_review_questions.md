# J2 peer-review — questions only

- **Date:** 2026-12-07
- **Total questions:** 21
- **Instructions:** see `docs/j2_peer_review_brief.md`.

For each question, write next to it: **OK** / **AMBIGUOUS** / **WRONG-GOLD** / **SUGGESTED REFORMULATION**.

1. **q033** — How does the Depends() shortcut work when using a Python class as a FastAPI dependency?

   → Verdict: ______   Comment: __________________________

2. **q027** — When should you use Celery instead of FastAPI's built-in BackgroundTasks?

   → Verdict: ______   Comment: __________________________

3. **q029** — How do you receive a single scalar parameter like an int as a JSON body field instead of a query parameter?

   → Verdict: ______   Comment: __________________________

4. **q009** — Which environment variables configure FastAPI to auto-export OpenTelemetry data to an OTLP endpoint with auth headers?

   → Verdict: ______   Comment: __________________________

5. **q018** — Why should username and password strings be UTF-8 encoded to bytes before using secrets.compare_digest() in HTTP Basic auth?

   → Verdict: ______   Comment: __________________________

6. **q051** — How do you construct a one-element tuple in Python, and why aren't parentheses alone sufficient?

   → Verdict: ______   Comment: __________________________

7. **q003** — How do you stream a file download with FileResponse and specify the filename sent in Content-Disposition?

   → Verdict: ______   Comment: __________________________

8. **q021** — How can I install FastAPI's bundled AI agent skill non-interactively for Claude Code?

   → Verdict: ______   Comment: __________________________

9. **q036** — How do you force a FastAPI dependency to run every time instead of reusing its per-request cached value?

   → Verdict: ______   Comment: __________________________

10. **q006** — Why is loading an ML model inside a FastAPI lifespan handler better than loading it at module import time for tests?

   → Verdict: ______   Comment: __________________________

11. **q031** — What defines a browser "origin" for CORS, and why are localhost:80 and localhost:8080 different origins?

   → Verdict: ______   Comment: __________________________

12. **q024** — How do you mount a Strawberry GraphQL schema onto a FastAPI application?

   → Verdict: ______   Comment: __________________________

13. **q049** — How do you delete a slice from a Python list or remove a variable binding completely with del?

   → Verdict: ______   Comment: __________________________

14. **q002** — How can I return an HTMLResponse object directly from a FastAPI endpoint while still documenting text/html in OpenAPI?

   → Verdict: ______   Comment: __________________________

15. **q034** — In Annotated[MyClass, Depends(MyClass)], which part does FastAPI use to inspect parameters and solve the dependency?

   → Verdict: ______   Comment: __________________________

16. **q008** — Do FastAPI lifespan startup and shutdown handlers on the main app run for mounted sub-applications?

   → Verdict: ______   Comment: __________________________

17. **q030** — How can I nest a single Pydantic body model under its parameter name in the JSON payload?

   → Verdict: ______   Comment: __________________________

18. **q010** — How do you prevent duplicate OpenTelemetry exports in FastAPI when another library already sets up global exporters?

   → Verdict: ______   Comment: __________________________

19. **q045** — How does the execution order of multiple for and if clauses work inside a Python list comprehension?

   → Verdict: ______   Comment: __________________________

20. **q025** — Why are FastAPI's built-in ORJSONResponse and UJSONResponse classes deprecated?

   → Verdict: ______   Comment: __________________________

21. **q035** — How can I reuse an Annotated dependency declaration across multiple FastAPI routes without duplicating Depends()?

   → Verdict: ______   Comment: __________________________
