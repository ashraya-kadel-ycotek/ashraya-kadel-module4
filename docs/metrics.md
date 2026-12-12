# Metric definitions

The business's own definitions, from the Module 3 report requirements. Use these formulas exactly.
Each definition sits on one line.

## Base measures
- **Gross Sales**: sum of `SLS_AMT`.
- **Discount**: sum of `DISCOUNT`.
- **Net Sales**: sum of `NET_SALES`.
- **Units**: sum of `SLS_QTY`.
- **Transactioncount**: count of distinct `TRANSACTION_ID`.
- **Active Locations**: count of distinct locations with non-zero Net Sales in the period.

## Derived measures
- **ABV** (Average Basket Value): Net Sales ÷ Transactioncount.
- **UPT** (Units per Transaction): Units ÷ Transactioncount.
- **ASP** (Average Selling Price): Net Sales ÷ Units.
- **Discount %**: (Discount ÷ Gross Sales) multiplied by 100. A rise is usually bad news. 
- **Sales per Location**: Net Sales ÷ Active Locations.
- **Running Total in Quarter**: cumulative sum from the first day of the quarter.
- **Contribution %**: a row's Net Sales ÷ Net Sales of all rows at the total level.

## Prior year
- **CY**: metric calculated in the same year, matched on the same ISO year,ISO quarter, ISO week and day of the week (`ISO_YEAR_NUMBER`, `QUARTER_NUMBER`, `WEEK_OF_QUARTER_NUMBER`,`DAY_OF_WEEK_NUMBER`) 
- **PY**: the same metric one year earlier, matched on the same ISO year,ISO quarter, ISO week and day of the week (`ISO_YEAR_NUMBER - 1`, same `QUARTER_NUMBER`,same `WEEK_OF_QUARTER_NUMBER`, same `DAY_OF_WEEK_NUMBER`) [Make sure that you match based on ISO week and day of the week. Dont blindly link same calendar dates. For Example: 2025 Q2 Week 1 Monday may not be the same date as 2026 Q2 Week 1 Monday]
- **YoY**: this year minus PY.[Check ISO Year]
- **YoY %**: YoY ÷ PY.
- **Like for Like**: for a period still in progress, compare only the days that have happened this year.

## Item performance bands (Report 2)
- **Performance Band**: rank items by Net Sales over the period, highest first, and take a running share of total Net Sales. Band A is the first 80%, Band B the next 15%, Band C the last 5%, and Band D consists the count of the items that havent been sold i.e, 0 net sales or negative net sales in the mentioned time period.. [If item A takes running net sales from <80% to >=80%, then item A will fall in Band A. Also, if Item A and Item B have the same Net Sales over the selected period, both should fall on the same Band (exceptional cases)].
- **Band recalculation**: bands are recalculated for whatever is filtered, so an item can be Band A for the chain and Band C in one district.
- **Sales Mix %**: a band's Net Sales ÷ Net Sales of all bands in the same group.
- **Units Mix %**: the same as Sales Mix %, on Units.
- **Discount Penetration**: Net Sales on lines that carry a discount ÷ Net Sales.
- **Band Item Count**: Number of items on the selected Band.
- **Band Item %**: Particular Band item count/ Total item count in %
- **Band Movement Summary**: From Band -> To Band [The band transition of an item from the mentioned earlier quarter to the mentioned later quarter and all the quarters in betwee if asked.]
- **Average Sales per Transaction**: Net Sales of the item/ total transaction count of that particular item for mentioned time period.
