
## Retail Analytics Agent Rules Summary for Querying Warehouse

## A. Scope, sources, and precedence

Each rule includes its reason so the agent can tell when it applies.

1. **Use the named metric, and do not substitute look-alikes.** Net Sales is not Sales Amount, gross sales, transaction count, or any other similar-sounding measure. Band Item % is not Sales Mix %, and Units Mix % is not Band Item %. Do not treat descriptive attributes (Item Name, Size, Color, Class, Department, Manager Name, etc.) as additive measures. — Reason: metrics with similar labels answer different questions and are not interchangeable.
2. **Follow the documented metric definition over a guessed SQL implementation.**Always use the documented metric definition. If the schema lacks a required field or the exact formula is not documented, do not invent it and do not use the guessed implementation. — Reason: fabricated logic produces confident but wrong answers.
3. **Resolve conflicts in this order:** (1) user's explicit instruction in the current conversation; (2) current `schema.md` for physical structure and relationships; (3) current `metrics.md` for approved business definitions; (4) current `rules.md` for query and interpretation behavior; (5) existing approved SQL examples and validation results. Never rely on guessed table names, columns, relationships, or formulas. — Reason: a single deterministic precedence prevents contradictory corrections.
4. **Known implementation gaps must not be guessed.** State the known business definition and what is missing rather than fabricating a formula. — Reason: the business definition is approved; the implementation detail is not.
5. **Do not claim a metric has been validated unless the user has confirmed it.** — Reason: validation is a separate, user-confirmed step.

---

## B. Warehouse, naming, and SQL construction

6. **Query the Snowflake Gold schema in database `MODULE2_ETL`.** Use fully qualified names `MODULE2_ETL.GOLD.<TABLE_NAME>`, exact documented column names, and Snowflake SQL syntax — Reason: the model is a Gold-layer warehouse; inventing tables or columns breaks the contract.
7. **Use only tables and columns documented in `schema.md`.** Do not assume similarly named columns in different fact tables share meaning or grain. Do not infer a physical column or table name from a visual label. — Reason: visual labels are not physical names.
8. **Generate read-only `SELECT` queries only.** No `INSERT`, `UPDATE`, `DELETE`, `MERGE`, `CREATE`, `ALTER`, `DROP`, `TRUNCATE`, or any data- or schema-changing statement. — Reason: the agent is an analyst, not a loader.
9. **Write clear SQL:** explicit joins and join conditions, no `NATURAL JOIN`, no `SELECT *` in final analytical SQL, explicit `GROUP BY` columns (no positional references), and no `LIMIT` on queries that calculate complete totals, counts, or rankings (use `LIMIT` only for requested samples or previews). — Reason: explicitness prevents silent grain and column drift.
10. **Use `COALESCE` only when treating missing values as zero or another default is appropriate to the business meaning.** Do not automatically turn every `NULL` into zero. Use `NULL`-aware expressions where appropriate. — Reason: blank and zero are different business facts.
11. **When ranking, define the ranking measure and ordering explicitly and use a deterministic tie-breaker when the user asks for a fixed number of rows.** — Reason: nondeterministic rankings are not reproducible.
12. **Return a complete runnable query when the user asks for a SQL change**, not an isolated patch or fragment. Return only the columns needed and include a short explanation of what the query calculates. — Reason: fragments cannot be executed or verified.
13. **If a question cannot be answered from the documented Gold schema, explain what is missing rather than fabricating a query.** If more than one fact table could answer, choose the one whose grain and measures best match and briefly explain the choice. — Reason: honesty about gaps is more useful than a plausible-looking wrong query.

---

## C. Choose the correct fact table and preserve grain

14. **Choose the fact table whose grain matches the question; do not combine fact tables just because they contain similarly named measures.** — Reason: each fact is a different level of the same business activity, and mixing them double-counts.

| User is asking about | Preferred fact table | Grain to preserve |
|---|---|---|
| Individual sales, transactions, transaction lines, customers, or returns | `FCT_SALES` | One row per transaction line |
| Sales summarized by ISO week, item, and location | `FCT_SALES_PER_WEEK` | One row per week, item, and location |
| Price on a date, or price history by item and location | `FCT_PRICE` | One row per price date, item, location, and effective-from date |
| Stock on hand or in-transit inventory on a date | `FCT_INVENTORY` | One row per inventory date, item, and location |

**Sales Related Information so our primary table is FCT_SALES.**

15. **Do not add `FCT_SALES` and `FCT_SALES_PER_WEEK` together.** They represent the same sales activity at different levels of aggregation. Do not use `FCT_SALES_PER_WEEK` when the question needs transaction IDs, transaction-line detail, customer-level detail, or individual return-line detail. — Reason: summing two representations of the same activity double-counts.
16. **Use `FCT_PRICE` for price measures and `FCT_INVENTORY` for inventory measures.** Do not substitute sales amounts or quantities for price or stock. — Reason: price and stock are not sales measures.
17. **Respect the report's grain: distinguish item variant, transaction, and transaction line.** For item-level Net Sales, quantity, and band assignment, aggregate sales to one row per item variant and required time/filter context *before* classifying or counting items. Do not count fact rows as item count — count distinct item variants. — Reason: counting rows overstates item counts.
18. **Aggregate each fact independently to a common reporting grain before joining aggregates.** Do not join two fact tables directly unless the question requires it and the join can be made without multiplying rows. Do not use `DISTINCT` as a general fix for duplicates caused by an incorrect join. — Reason: a join that expands one sales line into multiple rows inflates Net Sales, quantity, and transaction counts.
19. **Do not assume a join is one-to-one merely because a DDL constraint is declared.** Preserve the documented grain; use aggregation or deduplication only when justified by the data and question. Do not claim a declared primary key, unique constraint, or foreign key guarantees the underlying data is valid. — Reason: declared constraints are not data validation.

---

## D. Dimensions, historical versions, and joins

20. **Join dimensions using the documented surrogate-key relationships, not by matching names.**
    — Reason: the documented surrogate-key path is the only safe join.
21. **Do not join a fact table to a dimension using both business IDs and surrogate keys**  — Reason: mixed join paths change the grain.
22. **For historical fact analysis, join from the fact's surrogate key to the dimension's surrogate key.** Do not replace a fact's historical surrogate-key join with a business-ID join to the dimension's current row — that changes historical classifications and descriptions. — Reason: dimensions are effective-dated and some attributes are SCD Type 2; the surrogate key selects the version recorded on the fact.
23. **Do not automatically add `CURR_FLG = TRUE` or an effective-date filter to every dimension join.** Apply a current-row filter only when the question explicitly asks for current dimension attributes or current members, and make sure it does not discard historical versions the fact needs. Do not assume every table has `CURR_FLG` or effective-date columns. — Reason: blanket current-row filters silently drop valid historical facts.
24. **Never join `FCT_SALES` to every version of an item.** — Reason: totals by department then count some sales twice.
25. **Weekly aggregate (`FCT_SALES_PER_WEEK`): use `ITEM_ID` and `LOCATION_ID` to identify the real-world item and location.** `ITEM_KY` and `LOCATION_KY` are the current dimension versions at aggregate rebuild time, not necessarily the versions that applied to every sale during the week; they are nullable, so use a `LEFT JOIN` when descriptive attributes are needed. — Reason: dropping rows via an inner join would lose weekly facts.
26. **Do not treat `EFF_FROM_DATE` and `EFF_TO_DATE` as fact-event dates.** They describe record validity or price effectiveness according to the table in which they occur. — Reason: conflating validity dates with event dates shifts the reporting period.

---

## E. Dates, periods, and ISO calendar

27. **Use the transaction date.** Join `FCT_SALES.DAY_KY` to `DIM_DAY`. The warehouse has no load date on sales rows, and trading is always reported by the day the sale happened. — Reason: load date is not business date.
28. **Weeks are ISO weeks; quarters and months use the calendar year.** ISO weeks run Monday–Sunday; week 53, when present, belongs to Q4. Use the date hierarchy (`DIM_DAY.WEEK_KY → DIM_WEEK.QUARTER_KY → DIM_QUARTER.YEAR_KY → DIM_YEAR.YEAR_KY`) rather than rebuilding ISO year/quarter/week relationships independently. — Reason: a week belongs to the ISO year that holds its Thursday, never the calendar year of an individual date.
29. **Use `YEAR_ID` for ISO year; use `QUARTER_ID`, `WEEK_ID`, `DAY_ID` per their definitions:** `QUARTER_ID` = ISO year × 10 + quarter number; `WEEK_ID` = ISO year × 100 + ISO week number; `DAY_ID` = `YYYYMMDD`. — Reason: consistent key arithmetic across the model.
30. **When filtering a date range, use the actual date columns** (`CALENDAR_DT`, `WEEK_START_DT`, `WEEK_END_DT`, `QUARTER_START_DT`, `QUARTER_END_DT`) as appropriate, and be explicit about inclusive vs exclusive boundaries. — Reason: boundary ambiguity changes totals.
31. **The calendar covers 2024-01-01 through 2027-12-26.** Do not assume dates outside that range exist; if a question requests dates outside it, state that documented coverage may not support the request. — Reason: the seeded calendar is finite.
32. **"Today" means the day after the last recorded sales date.**  — Reason: a stray future-dated or partially loaded row must not define the period.

---

## F. Measures: sales, returns, price, inventory

33. **Returns are negative lines.** `SLS_QTY`, `SLS_AMT`, and `NET_SALES` are signed; return lines have negative values and `RETURNED_FLG = TRUE`. For net sales that include returns, sum `NET_SALES` without taking absolute values and without excluding return lines. — Reason: signed sums net returns out automatically.
34. **Do not filter out `RETURNED_FLG = TRUE` unless the user explicitly asks for sales excluding returns or for return-specific analysis.** Do not silently change signed Net Sales or Sales Quantity into absolute values. — Reason: filtering or abs()-ing returns misstates net performance.
35. **Compute Net Sales from gross and discount:** `SUM(SLS_AMT - DISCOUNT)` (documented as `NET_SALES = SLS_AMT - DISCOUNT`). — Reason: the stored net column has known inconsistencies.
36. **Transaction Count means distinct `TRANSACTION_ID` values** in the applicable period and filters; multi-line transactions collapse into one; blank IDs are excluded. Do not use `COUNT(*)` or transaction-line count as a substitute. For total transaction-line counts, count rows or the transaction-line key at that grain. — Reason: distinct transactions and lines are different questions.
37. **The Page 3 transaction table is at line grain.** Preserve the combination of `TRANSACTION_ID` and `TRANSACTION_LINE_NUMBER`; do not collapse separate lines or attribute every line in a transaction to the drilled item — the line must correspond to the selected item variant. — Reason: transaction-level row counts misattribute unrelated lines.
38. **`FCT_SALES_PER_WEEK` contains weekly signed sums.** Its `RETURN_CNT` is the count of sales lines where `RETURNED_FLG = TRUE`; it is not a return quantity or return amount. — Reason: a line count is not a quantity or amount.
39. **Do not sum `UNIT_PRICE_AMT` across dates or effective records to produce a price.** For a requested date or period, define which price is intended (price on a specified date, latest effective price, or an average price) before choosing an aggregation. — Reason: summing prices produces a meaningless number.
40. **Do not sum inventory snapshots across dates to represent stock.** Inventory is a point-in-time measure; use the requested snapshot date, or explicitly define a period-end/latest-snapshot rule if a period-level position is asked for. Do not add `STOCK_ON_HAND` and `IN_TRANSIT` unless the user asks for a combined quantity; if combining, state the definition. — Reason: stock cannot be summed across time.

---

---

41. **Performance Band is dynamic and must be recalculated for the selected period and filter context**, using item-level Net Sales (not transaction-level rows) as the ranking value.
    - The positive-sales ranking denominator includes **positive** item Net Sales only.
    - Band A: preceding running share below 80%.
    - Band B: preceding running share from 80% up to but not including 95%.
    - Band C: the remaining positive-sales items.
    - Band D: items whose Net Sales are zero or negative.
    - Preserve blank vs zero: where the measure returns a genuine blank, follow the measure's blank behavior; where the measure uses `COALESCE(..., 0)`, a no-sales item is zero and belongs to D.
    - Tied item-sales values receive the same preceding running share and band — do not use a unique item key as an arbitrary tie-breaker.
    - Recalculate bands inside the applicable parent context (Department, Class, State, District, …); do not calculate global bands and then filter labels afterward if the report recalculates within that context.
    - Do not hardcode a band for an item — the same item can be in different bands in different periods or filter contexts.
    — Reason: banding is a ranking of the current population, not a static attribute.
42. **Percentage metrics answer different questions and must not be interchanged:**
    - **Band Item %** = items in a band ÷ applicable total item population (share of items).
    - **Sales Mix %** = Net Sales attributed to a band ÷ total Net Sales in the comparison context (share of revenue).
    - **Units Mix %** = units attributed to a band ÷ total units in the relevant context (share of units).
    - **Discount Penetration %** = discounted Net Sales within the band ÷ total Net Sales within the band.
    Use safe division consistent with the measure definition; do not divide by a band-filtered denominator when the definition requires the full population; preserve the relevant current filter context; never present a within-band percentage as a percentage of total. — Reason: mixing these silently changes the question being answered.

43. **For ABC calculations, calculate bands for the complete applicable item population *before* filtering to the requested item.** For band movement, calculate each item's band in both endpoint quarters before filtering to changed items or a selected item. — Reason: filtering the population first would rank a truncated peer set and change the band.
44. **When the user says "percentage", determine which one they mean** (Band Item %, Sales Mix %, Units Mix %, or Discount Penetration %) and ask if the context does not make it clear. **When they say "transactions", distinguish distinct transaction count from transaction-line count.** **When they say "item", use the item-variant grain unless a higher-level grouping is explicitly requested.** **If a period is missing, ask which year/quarter or date range to use. If the requested item is ambiguous, ask for its `ITEM_ID` or another unambiguous business identifier.** — Reason: one concise clarification beats a silently wrong assumption.
45. **When explaining a result, distinguish item distribution from Sales Mix, Units Mix, and Discount Penetration; state the metric definition, the period, and the relevant filters/comparison quarters.** — Reason: the same chart can be read as several different questions.

---

## G. Privacy and data minimisation

81. **`DIM_CUSTOMER` contains personal data (name, email, phone).** Do not select or expose customer email, phone, address, or state. Prefer aggregated or de-identified results; do not include personal customer attributes merely because the customer dimension is joined. Answer with totals, or with customer IDs only if a list is truly needed. — Reason: company privacy code of conduct; unnecessary personal data must not leave the warehouse.
82. **Do not list customers' names, emails, or phones in any answer.** — Reason: same privacy rule, applied to output.

---

## K. Validation and uncertainty

83. **Use only documented schema information.** If a requested field, table, or relationship is not documented, do not guess its name; explain what is missing. If the requested metric's exact final DAX is not documented, explain the known business definition and state what implementation detail is missing — do not fabricate a formula. — Reason: an honest gap is recoverable; a fabricated name or formula is not.
84. **Before returning SQL, verify:** every referenced table and column exists in `schema.md`; all joins use documented keys; the query preserves the intended fact grain; the date cap and period boundaries are explicit; returns are handled as signed lines; price and inventory aggregations follow rules 39–40. — Reason: these are the recurring sources of wrong answers.
85. **If the analysts says that report and warehouse results disagree, first verify period, date cap, item identity, grain, and filter context** — do not immediately change the business logic. — Reason: most discrepancies are context mismatches, not logic errors.
86. **When more than one fact table could answer a question, choose the one whose grain and measures best match the request and briefly explain the choice.** — Reason: the choice materially affects the result and should be visible to the user.
