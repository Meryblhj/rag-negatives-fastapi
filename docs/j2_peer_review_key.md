# J2 peer-review — ANSWER KEY (NOT FOR THE REVIEWER)

Only Ayoub and the teammate coordinating J2 should open this while
reviewing `docs/j2_peer_review_questions.md`.

### 1. q033
- **Question:** How does the Depends() shortcut work when using a Python class as a FastAPI dependency?
- **Gold chunk:** `chunk_051bbb39c222`
- **Page:** `fastapi/tutorial/dependencies/classes-as-dependencies.txt`
- **Section:** `Shortcut { #shortcut }`
- **Snippet:** Prefer to use the `Annotated` version if possible.…

### 2. q027
- **Question:** When should you use Celery instead of FastAPI's built-in BackgroundTasks?
- **Gold chunk:** `chunk_e644c5981e11`
- **Page:** `fastapi/tutorial/background-tasks.txt`
- **Section:** `Technical Details { #technical-details } / Caveat { #caveat } / Recap { #recap }`
- **Snippet:** It's still possible to use `BackgroundTask` alone in FastAPI, but you have to create the object in your code and return a Starlette `Response` including it.…

### 3. q029
- **Question:** How do you receive a single scalar parameter like an int as a JSON body field instead of a query parameter?
- **Gold chunk:** `chunk_ebf68c2252d6`
- **Page:** `fastapi/tutorial/body-multiple-params.txt`
- **Section:** `Singular values in body { #singular-values-in-body } / Multiple body params and query { #multiple-body-params-and-query }`
- **Snippet:** For example, extending the previous model, you could decide that you want to have another key `importance` in the same body, besides the `item` and `user`.…

### 4. q009
- **Question:** Which environment variables configure FastAPI to auto-export OpenTelemetry data to an OTLP endpoint with auth headers?
- **Gold chunk:** `chunk_05eb90da5000`
- **Page:** `fastapi/advanced/opentelemetry.txt`
- **Section:** `FastAPI Cloud { #fastapi-cloud } / Other monitoring services { #other-monitoring-services } / Run the app { #run-the-app }`
- **Snippet:** ## FastAPI Cloud { #fastapi-cloud }…

### 5. q018
- **Question:** Why should username and password strings be UTF-8 encoded to bytes before using secrets.compare_digest() in HTTP Basic auth?
- **Gold chunk:** `chunk_11e72fed54ab`
- **Page:** `fastapi/advanced/security/http-basic-auth.txt`
- **Section:** `Check the username { #check-the-username }`
- **Snippet:** For this, use the Python standard module [`secrets`](https://docs.python.org/3/library/secrets.html) to check the username and password.…

### 6. q051
- **Question:** How do you construct a one-element tuple in Python, and why aren't parentheses alone sufficient?
- **Gold chunk:** `chunk_ae259bc5d188`
- **Page:** `python/data_structures.txt`
- **Section:** `5.3. Tuples and Sequences / 5.4. Sets`
- **Snippet:** A special problem is the construction of tuples containing 0 or 1 items: the…

### 7. q003
- **Question:** How do you stream a file download with FileResponse and specify the filename sent in Content-Disposition?
- **Gold chunk:** `chunk_8f188b0e5994`
- **Page:** `fastapi/advanced/custom-response.txt`
- **Section:** ``StreamingResponse` { #streamingresponse } / `FileResponse` { #fileresponse }`
- **Snippet:** Instead of returning a `StreamingResponse` directly, you should probably follow the style in [Stream Data](./stream-data.md), it's much more convenient and hand…

### 8. q021
- **Question:** How can I install FastAPI's bundled AI agent skill non-interactively for Claude Code?
- **Gold chunk:** `chunk_2ca9a08f18c3`
- **Page:** `fastapi/ai-development.txt`
- **Section:** `Develop with AI { #develop-with-ai } / Install the skill { #install-the-skill } / Install without prompts { #install-without-prompts } / Configure your app { #configure-your-app } / Run your app { #run-your-app }`
- **Snippet:** # Develop with AI { #develop-with-ai }…

### 9. q036
- **Question:** How do you force a FastAPI dependency to run every time instead of reusing its per-request cached value?
- **Gold chunk:** `chunk_00daefb90e9f`
- **Page:** `fastapi/tutorial/dependencies/sub-dependencies.txt`
- **Section:** `Using the same dependency multiple times { #using-the-same-dependency-multiple-times } / Recap { #recap }`
- **Snippet:** In an advanced scenario where you know you need the dependency to be called at every step (possibly multiple times) in the same request instead of using the "ca…

### 10. q006
- **Question:** Why is loading an ML model inside a FastAPI lifespan handler better than loading it at module import time for tests?
- **Gold chunk:** `chunk_7bd80c947342`
- **Page:** `fastapi/advanced/events.txt`
- **Section:** `Use Case { #use-case } / Lifespan { #lifespan }`
- **Snippet:** You could load it at the top level of the module/file, but that would also mean that it would **load the model** even if you are just running a simple automated…

### 11. q031
- **Question:** What defines a browser "origin" for CORS, and why are localhost:80 and localhost:8080 different origins?
- **Gold chunk:** `chunk_ddd830d78f35`
- **Page:** `fastapi/tutorial/cors.txt`
- **Section:** `CORS (Cross-Origin Resource Sharing) { #cors-cross-origin-resource-sharing } / Origin { #origin } / Steps { #steps } / Wildcards { #wildcards }`
- **Snippet:** # CORS (Cross-Origin Resource Sharing) { #cors-cross-origin-resource-sharing }…

### 12. q024
- **Question:** How do you mount a Strawberry GraphQL schema onto a FastAPI application?
- **Gold chunk:** `chunk_5d4a1ecfaa9e`
- **Page:** `fastapi/how-to/graphql.txt`
- **Section:** `GraphQL with Strawberry { #graphql-with-strawberry } / Older `GraphQLApp` from Starlette { #older-graphqlapp-from-starlette }`
- **Snippet:** If you need or want to work with **GraphQL**, [**Strawberry**](https://strawberry.rocks/) is the **recommended** library as it has the design closest to **FastA…

### 13. q049
- **Question:** How do you delete a slice from a Python list or remove a variable binding completely with del?
- **Gold chunk:** `chunk_08b60536b927`
- **Page:** `python/data_structures.txt`
- **Section:** `5.2. The del statement / 5.3. Tuples and Sequences`
- **Snippet:** ```…

### 14. q002
- **Question:** How can I return an HTMLResponse object directly from a FastAPI endpoint while still documenting text/html in OpenAPI?
- **Gold chunk:** `chunk_09ba93fe6fbe`
- **Page:** `fastapi/advanced/custom-response.txt`
- **Section:** `Document in OpenAPI and override `Response` { #document-in-openapi-and-override-response } / Return an `HTMLResponse` directly { #return-an-htmlresponse-directly } / Available responses { #available-responses }`
- **Snippet:** ### Document in OpenAPI and override `Response` { #document-in-openapi-and-override-response }…

### 15. q034
- **Question:** In Annotated[MyClass, Depends(MyClass)], which part does FastAPI use to inspect parameters and solve the dependency?
- **Gold chunk:** `chunk_25a07884056a`
- **Page:** `fastapi/tutorial/dependencies/classes-as-dependencies.txt`
- **Section:** `Type annotation vs `Depends` { #type-annotation-vs-depends }`
- **Snippet:** Prefer to use the `Annotated` version if possible.…

### 16. q008
- **Question:** Do FastAPI lifespan startup and shutdown handlers on the main app run for mounted sub-applications?
- **Gold chunk:** `chunk_87caa8d4c1e9`
- **Page:** `fastapi/advanced/events.txt`
- **Section:** ``shutdown` event { #shutdown-event } / `startup` and `shutdown` together { #startup-and-shutdown-together } / Technical Details { #technical-details } / Sub Applications { #sub-applications }`
- **Snippet:** But `open()` doesn't use `async` and `await`.…

### 17. q030
- **Question:** How can I nest a single Pydantic body model under its parameter name in the JSON payload?
- **Gold chunk:** `chunk_6652bec86f7a`
- **Page:** `fastapi/tutorial/body-multiple-params.txt`
- **Section:** `Embed a single body parameter { #embed-a-single-body-parameter } / Recap { #recap }`
- **Snippet:** ```python…

### 18. q010
- **Question:** How do you prevent duplicate OpenTelemetry exports in FastAPI when another library already sets up global exporters?
- **Gold chunk:** `chunk_0211793f827e`
- **Page:** `fastapi/advanced/opentelemetry.txt`
- **Section:** `Run the app { #run-the-app } / Customize telemetry { #customize-telemetry } / Configure providers and exporters { #configure-providers-and-exporters }`
- **Snippet:** Open your monitoring service and find `my-api`. After the next export, you can see a trace with a `GET /items/{item_id}` span, along with metrics for request co…

### 19. q045
- **Question:** How does the execution order of multiple for and if clauses work inside a Python list comprehension?
- **Gold chunk:** `chunk_598b432d6526`
- **Page:** `python/data_structures.txt`
- **Section:** `5.1.3. List Comprehensions`
- **Snippet:** ```…

### 20. q025
- **Question:** Why are FastAPI's built-in ORJSONResponse and UJSONResponse classes deprecated?
- **Gold chunk:** `chunk_f9d851e97abc`
- **Page:** `fastapi/reference/responses.txt`
- **Section:** `Custom Response Classes - File, HTML, Redirect, Streaming, etc. / FastAPI Responses / Starlette Responses`
- **Snippet:** # Custom Response Classes - File, HTML, Redirect, Streaming, etc.…

### 21. q035
- **Question:** How can I reuse an Annotated dependency declaration across multiple FastAPI routes without duplicating Depends()?
- **Gold chunk:** `chunk_0ea10e6d6c6c`
- **Page:** `fastapi/tutorial/dependencies/index.txt`
- **Section:** `Share `Annotated` dependencies { #share-annotated-dependencies } / To `async` or not to `async` { #to-async-or-not-to-async }`
- **Snippet:** Code example: docs_src/dependencies/tutorial001_02.py…
