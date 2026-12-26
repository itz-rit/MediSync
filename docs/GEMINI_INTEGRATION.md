# Administrative assistant for synthetic staging

## Configuration

Use the ignored backend environment file only. The local staging launcher reads these settings on startup.

| Backend setting | Staging value |
| --- | --- |
| GEMINI_ENABLED | true after a successful structured response check |
| GEMINI_MODEL | gemini-3.5-flash-lite |
| GEMINI_API_KEY | Private value from the approved Google AI Studio project |
| N8N_ENABLED | false |

The model was returned by the official Google Gen AI SDK model list with generateContent support. Google lists [structured output support](https://ai.google.dev/gemini-api/docs/models/gemini-3.5-flash-lite) and [free-tier standard text pricing](https://ai.google.dev/gemini-api/docs/pricing). Verify project tier and quota in AI Studio. Listing a model does not establish billing status. Do not add billing, expose the key to Vite or publish environment files.

Start the two loopback services using the [README](../README.md#local-supabase-staging). Sign in as Hospital Administrator or Super Administrator and open **AI assistant**. To disable outbound generation set GEMINI_ENABLED=false and restart the API. Hosted defaults remain off.

## Data flow

The React portal submits a question to POST /api/v1/ai/chat. FastAPI checks the administrator role and classifies the question locally. The SDK receives a fixed topic, allowlisted KPI names and numeric or null values. Raw questions, identifiers, database rows, names, notes and medicine labels stay out of the provider prompt. Use synthetic data only. Aggregates over small populations still require privacy review before any broader use.

Gemini orders up to six keys from a constrained JSON array. FastAPI rejects unknown keys, appends the other metrics in their original order and renders the answer from database values and locally calculated notes. Model prose cannot replace a figure. The conversations table stores the actor reference, topic and source alongside standard record metadata. Regression runs therefore add conversation records.

| Try this question | Expected comparison |
| --- | --- |
| Hospital operational summary | Today's bookings, visits and queue timings |
| Appointment trends | Week-to-date bookings and visits versus the same days last week |
| Bed occupancy | Occupied beds, total beds and occupancy percentage |
| Pharmacy demand | Sum of seven-day estimates and number of batches below projected demand |
| Revenue analytics | Simulated receipts in INR for the same week-to-date comparison |
| Administrative KPI interpretation | Today's operational indicators and departmental observations |

The staging inventory estimator scales recent negative stock movements using the existing rolling baseline. Demand is an estimate. Verify it separately from actual inventory. Dates use the hospital timezone.

## Verification and failure handling

Check the source label on each rendered response. **Gemini ordering** indicates a validated live ranking. **Local** indicates local mode or an unsupported question. **Local fallback** preserves deterministic ordering when a provider response fails validation or generation fails. The SDK is configured for one attempt and a 10-second request timeout. Database and UI work add to end-to-end latency.

Run `python -m pytest -q` from backend. Tests intercept the SDK to simulate timeout, HTTP 429, HTTP 503, malformed JSON, empty results and unknown keys without spending quota. They check that question text and local labels stay out of prompts, that a PostgreSQL decimal demand aggregate becomes a JSON number and that unauthorized callers receive 403.

## Staging evidence, 26 December 2026

The final Hospital Administrator browser run returned HTTP 200 and Gemini ordering for all six questions. The React answer and source label matched the API response for each. Independent read-only SQL over a certificate-verified direct connection matched all 98 returned KPI values, including metrics shared across topics. These are historical synthetic test results.

- Daily summary showed two bookings, one visit and INR 619 in simulated receipts.
- For 21–26 December versus 14–19 December, bookings increased from 83 to 108 and visits decreased from 68 to 40. Simulated receipts decreased from INR 55,600 to INR 36,119.
- The occupancy snapshot showed 73 of 100 beds occupied. The seven-day rolling estimate was 557.65 units across batches, with two batches below projected demand.
- The first pharmacy requests fell back locally because the PostgreSQL demand sum used a decimal type. Normalizing that aggregate before the numeric allowlist check restored live ranking. The final test also used a constrained list of accepted response keys.

The staging runs added 13 conversation rows, including two fallback records. The resulting application row count was 18,197. No migration or clinical workflow write was needed. The direct audit connection was temporary. The saved database URL and hosted provider flags were unchanged.
