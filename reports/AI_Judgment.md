# AI Judgment and Responsible AI

## 1. Role of Generative AI

Generative AI was used as a development and analytical assistant rather than as an authoritative source of numerical results.

| Application | AI assistance | Verification |
|---|---|---|
| Data cleaning | Suggested cleaning strategies and preprocessing logic | Row counts and duplicate conflict audits |
| SQL analysis | Assisted in constructing analytical queries | Database and dashboard reconciliation |
| Experiment analysis | Suggested statistical methods | Customer-level tests and confidence intervals |
| Forecasting | Assisted with model selection | Walk-forward historical backtesting |
| Dashboard | Assisted with visualisation and interface development | Interactive testing and KPI validation |
| Ask NightOwl | Interpreted natural-language questions | Structured request validation and local calculations |

## 2. Where AI Was Wrong

During testing of the Gemini-powered analytical assistant, the following question was submitted:

**"What share of midnight shoppers in Bangalore purchased twice or more?"**

Gemini incorrectly interpreted this as a general customer behaviour question rather than a city-specific night repeat-rate question.

| Parameter | Incorrect interpretation | Expected interpretation |
|---|---|---|
| Topic | Customer behaviour | KPI |
| Metric | None | Repeat rate |
| City | Not retained | Bengaluru |
| Hour band | Night | Night |

The incorrect interpretation returned an overall night adoption rate of **21.35%**, whereas the requested Bengaluru night repeat rate was approximately **85.95%**, as independently verified by the local analytical engine.

Although the returned adoption rate was numerically correct for its own metric, it did not answer the user's question.

## 3. Corrective Action

Application-level validation was introduced to recognise explicit repeat-purchase expressions, including:

- Repeat rate
- Purchased twice or more
- Ordered at least twice
- Placed two or more orders

City aliases such as Bangalore and Bengaluru are also handled through local interpretation.

When an explicit repeat-rate intent is detected, the application can correct the AI-generated request before executing the analytical calculation.

The local engine was independently verified for the Bengaluru repeat-rate metric. The original ambiguous phrasing should also be retested through Gemini to confirm the correction end to end.

## 4. Responsible AI Architecture

The language model interprets the user's question into a structured analytical request.

The application subsequently validates that request and calculates the answer locally using verified analytical datasets.

The language model is not responsible for directly generating financial figures or executing arbitrary SQL.

Safeguards include:

- Structured request validation using Pydantic.
- Restricted analytical topics and metrics.
- Validation of cities, hour bands and week ranges.
- Deterministic local calculations.
- Supporting evidence and source transparency.
- Visibility of interpreted analytical requests.
- Local fallback during API failures.
- API credentials stored separately from source code.
- No raw customer-level dataset sent to Gemini.

## 5. Independent Validation

The final analytical pipeline passed all 24 reconciliation checks, covering order counts, duplicate handling, financial metrics, dashboard calculations and forecast consistency.

These checks establish internal analytical consistency rather than independent verification against the competition's private answer key.

## 6. Limitations

- Generative AI may misunderstand ambiguous natural-language questions.
- Complex or unsupported analytical requests may require clarification.
- API latency, availability and usage limits may affect response times.
- Statistical significance does not necessarily imply business significance.
- Observational customer behaviour analysis cannot establish causality.
- Forecasts remain uncertain because only eight weeks of night demand history are available.

## 7. Conclusion

AI accelerated development and improved accessibility, but analytical correctness remained dependent on validated data, reproducible calculations, statistical testing and human judgment.

The guiding principle of this project is:

**AI interprets. Code calculates. Evidence verifies. Humans decide.**