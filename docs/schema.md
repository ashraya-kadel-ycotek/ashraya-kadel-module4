# Warehouse schema — Snowflake Gold

>
> **Platform:** Snowflake  
> **Database:** `MODULE2_ETL`  
> **Schema:** `GOLD`  
> **Fully qualified table format:** `MODULE2_ETL.GOLD.<TABLE_NAME>`
>


## 1. Warehouse structure

### 1.1 Tables

**Fact tables**
- `FCT_SALES`
- `FCT_PRICE`
- `FCT_INVENTORY`
- `FCT_SALES_PER_WEEK`

**Dimension tables**
- Date hierarchy: `DIM_YEAR`, `DIM_QUARTER`, `DIM_WEEK`, `DIM_DAY`
- Product hierarchy: `DIM_COMPANY`, `DIM_DEPARTMENT`, `DIM_CLASS`, `DIM_ITEM`
- Location hierarchy: `DIM_STATE`, `DIM_DISTRICT`, `DIM_LOCATION`
- Customer: `DIM_CUSTOMER`

### 1.2 Dimension hierarchies

**Date hierarchy**

`DIM_YEAR` → `DIM_QUARTER` → `DIM_WEEK` → `DIM_DAY`

The date hierarchy uses ISO 8601 conventions:
- Weeks run Monday through Sunday.
- ISO day-of-week numbering is Monday = 1 through Sunday = 7.
- ISO quarters are 13-week blocks: weeks 1–13, 14–26, 27–39, and 40–52. Week 53, when present, belongs to Q4.
- `YEAR_ID` represents the ISO year.
- `QUARTER_ID` is `ISO_YEAR * 10 + quarter_number`.
- `WEEK_ID` is `ISO_YEAR * 100 + ISO_week_number`.
- `DAY_ID` is in `YYYYMMDD` format.

**Product hierarchy**

`DIM_COMPANY` → `DIM_DEPARTMENT` → `DIM_CLASS` → `DIM_ITEM`

- A department belongs to a company.
- A class belongs to a department.
- An item belongs to a class.
- `DIM_DEPARTMENT` includes `DEPARTMENT_MANAGER_NAME`.
- `DIM_CLASS` includes `CLASS_DESCRIPTION`.
- `DIM_ITEM` includes `ITEM_NAME`, `COLOR`, and `SIZE`.

**Location hierarchy**

`DIM_STATE` → `DIM_DISTRICT` → `DIM_LOCATION`

- A district belongs to a state.
- A location belongs to a district.
- `DIM_LOCATION` includes `LOCATION_NAME`, `ADDRESS_LINE`, and `LOCATION_TYPE`.

**Customer**

`DIM_CUSTOMER` contains customer attributes. `FCT_SALES` references it through `CUSTOMER_KY`.

## 2. Shared dimension and audit conventions

### 2.1 Surrogate and business keys

- Dimension surrogate keys use the `_KY` suffix.
- Business identifiers use the `_ID` suffix.
- Surrogate keys are defined as `AUTOINCREMENT`.
- The DDL comments state that load scripts must not supply `_KY` values on inserts; Snowflake generates them.
- Dimension effective dating uses `EFF_FROM_DATE`, `EFF_TO_DATE`, and `CURR_FLG`.
- `EFF_TO_DATE` defaults to `9999-12-31` in the dimension DDL.
- `CURR_FLG` defaults to `TRUE`.

### 2.2 Common audit and lineage columns

The dimensions and fact tables include these audit/lineage columns where shown in the DDL:

| Column | Meaning supported by the DDL |
|---|---|
| `REC_INS_TS` | Record insertion timestamp; defaults to `CURRENT_TIMESTAMP()` |
| `REC_UPDT_TS` | Record update timestamp; defaults to `CURRENT_TIMESTAMP()` |
| `SRC_SYS_CD` | Source-system code |
| `BATCH_ID` | Batch identifier; defined as `DATE` |
| `EFF_FROM_DATE` | Effective-from date, where present |
| `EFF_TO_DATE` | Effective-to date, where present |
| `CURR_FLG` | Current-record flag, where present |

These fields are not present on every fact table in exactly the same combination. Check each table's column list below.

## 3. Fact tables

### 3.1 `MODULE2_ETL.GOLD.FCT_SALES`

**Purpose:** Transaction-level sales fact.

**Grain:** One row per transaction line, uniquely identified by `(TRANSACTION_ID, TRANSACTION_LINE_NUMBER)`.

**Dimension relationships**
- `DAY_KY` → `DIM_DAY.DAY_KY`
- `ITEM_KY` → `DIM_ITEM.ITEM_KY`
- `LOCATION_KY` → `DIM_LOCATION.LOCATION_KY`
- `CUSTOMER_KY` → `DIM_CUSTOMER.CUSTOMER_KY`

The fact also stores the business identifiers and transaction date alongside the surrogate dimension keys.

| Column | Meaning |
|---|---|
| `SALES_KY` | Surrogate primary key |
| `TRANSACTION_ID` | Transaction/basket business identifier |
| `TRANSACTION_LINE_NUMBER` | Line number within the transaction |
| `SALES_DT` | Sales date |
| `ITEM_ID` | Item business identifier |
| `LOCATION_ID` | Location business identifier |
| `CUSTOMER_ID` | Customer business identifier |
| `DAY_KY` | Date dimension surrogate key |
| `ITEM_KY` | Item dimension surrogate key as of the sales date |
| `LOCATION_KY` | Location dimension surrogate key as of the sales date |
| `CUSTOMER_KY` | Customer dimension surrogate key |
| `SLS_QTY` | Sales quantity |
| `SLS_AMT` | Gross Sales amount |
| `DISCOUNT` | Discount amount |
| `NET_SALES` | Net sales; DDL comment defines it as `SLS_AMT - DISCOUNT`, signed |
| `RETURNED_FLG` | Indicates whether the transaction line is a return |
| `REC_INS_TS` | Record insertion timestamp |
| `REC_UPDT_TS` | Record update timestamp |
| `SRC_SYS_CD` | Source-system code |
| `BATCH_ID` | Batch date |

**Return convention documented in the DDL:** Return lines have negative `SLS_QTY`, `SLS_AMT`, and `NET_SALES`, with `RETURNED_FLG = TRUE`.

**Important DDL details**
- Primary key: `SALES_KY`.
- Unique grain constraint: `(TRANSACTION_ID, TRANSACTION_LINE_NUMBER)`.
- The DDL declares all four surrogate dimension keys as `NOT NULL`.
- `CUSTOMER_ID` and `CUSTOMER_KY` are separate columns; the DDL declares `CUSTOMER_KY NOT NULL`.

### 3.2 `MODULE2_ETL.GOLD.FCT_PRICE`

**Purpose:** Price fact.

**Grain:** One row per `(PRICE_DT, ITEM_ID, LOCATION_ID, EFF_FROM_DATE)`.

**Dimension relationships**
- `DAY_KY` → `DIM_DAY.DAY_KY`
- `ITEM_KY` → `DIM_ITEM.ITEM_KY`
- `LOCATION_KY` → `DIM_LOCATION.LOCATION_KY`

| Column | Meaning |
|---|---|
| `PRICE_KY` | Surrogate primary key |
| `PRICE_DT` | Price date |
| `ITEM_ID` | Item business identifier |
| `LOCATION_ID` | Location business identifier |
| `EFF_FROM_DATE` | Effective-from date for the price record; part of the business grain |
| `DAY_KY` | Date dimension surrogate key |
| `ITEM_KY` | Item dimension surrogate key as of `PRICE_DT` |
| `LOCATION_KY` | Location dimension surrogate key as of `PRICE_DT` |
| `UNIT_PRICE_AMT` | Unit price amount |
| `REC_INS_TS` | Record insertion timestamp |
| `REC_UPDT_TS` | Record update timestamp |
| `SRC_SYS_CD` | Source-system code |
| `BATCH_ID` | Batch date |
| `EFF_TO_DATE` | Effective-to date |

**Important DDL details**
- Primary key: `PRICE_KY`.
- Unique grain constraint: `(PRICE_DT, ITEM_ID, LOCATION_ID, EFF_FROM_DATE)`.
- The surrogate dimension keys are described as attributes as of `PRICE_DT`.

### 3.3 `MODULE2_ETL.GOLD.FCT_INVENTORY`

**Purpose:** Inventory snapshot fact.

**Grain:** One row per `(INVENTORY_DT, ITEM_ID, LOCATION_ID)`.

**Dimension relationships**
- `DAY_KY` → `DIM_DAY.DAY_KY`
- `ITEM_KY` → `DIM_ITEM.ITEM_KY`
- `LOCATION_KY` → `DIM_LOCATION.LOCATION_KY`

| Column | Meaning |
|---|---|
| `INVENTORY_KY` | Surrogate primary key |
| `INVENTORY_DT` | Inventory snapshot date |
| `ITEM_ID` | Item business identifier |
| `LOCATION_ID` | Location business identifier |
| `DAY_KY` | Date dimension surrogate key |
| `ITEM_KY` | Item dimension surrogate key as of `INVENTORY_DT` |
| `LOCATION_KY` | Location dimension surrogate key as of `INVENTORY_DT` |
| `STOCK_ON_HAND` | Stock-on-hand quantity |
| `IN_TRANSIT` | In-transit quantity |
| `REC_INS_TS` | Record insertion timestamp |
| `REC_UPDT_TS` | Record update timestamp |
| `SRC_SYS_CD` | Source-system code |
| `BATCH_ID` | Batch date |
| `EFF_FROM_DATE` | Effective-from date |
| `EFF_TO_DATE` | Effective-to date |

**Important DDL details**
- Primary key: `INVENTORY_KY`.
- Unique grain constraint: `(INVENTORY_DT, ITEM_ID, LOCATION_ID)`.
- The surrogate dimension keys are described as attributes as of `INVENTORY_DT`.

### 3.4 `MODULE2_ETL.GOLD.FCT_SALES_PER_WEEK`

**Purpose:** Weekly aggregated sales fact.

**Grain:** One row per `(WEEK_KY, ITEM_ID, LOCATION_ID)`.

**Dimension relationships**
- `WEEK_KY` → `DIM_WEEK.WEEK_KY`
- `ITEM_KY` → `DIM_ITEM.ITEM_KY`
- `LOCATION_KY` → `DIM_LOCATION.LOCATION_KY`

| Column | Meaning |
|---|---|
| `SALES_WEEK_KY` | Surrogate primary key |
| `WEEK_KY` | ISO week dimension surrogate key |
| `ITEM_ID` | Item business identifier; part of the business grain |
| `LOCATION_ID` | Location business identifier; part of the business grain |
| `ITEM_KY` | Item surrogate key; described as the current version as of the aggregate rebuild |
| `LOCATION_KY` | Location surrogate key; described as the current version as of the aggregate rebuild |
| `SLS_QTY` | Weekly signed sum of sales quantity |
| `SLS_AMT` | Weekly signed sum of sales amount |
| `DISCOUNT` | Weekly discount amount |
| `NET_SALES` | Weekly signed sum of net sales |
| `RETURN_CNT` | Count of sales lines where `RETURNED_FLG = TRUE` |
| `REC_INS_TS` | Record insertion timestamp |
| `REC_UPDT_TS` | Record update timestamp |
| `SRC_SYS_CD` | Source-system code |
| `BATCH_ID` | Batch date |

**Important DDL details**
- Primary key: `SALES_WEEK_KY`.
- Unique grain constraint: `(WEEK_KY, ITEM_ID, LOCATION_ID)`.
- `ITEM_KY` and `LOCATION_KY` are not part of the unique business grain and are nullable in the DDL.
- The DDL comment says the aggregate has one row per real-world item/location per week, even if the item or location dimension is re-versioned mid-week.
- `SLS_QTY`, `SLS_AMT`, and `NET_SALES` are signed sums; returns reduce them.

## 4. Dimension tables

### 4.1 Date dimensions

#### `MODULE2_ETL.GOLD.DIM_YEAR`

**Purpose:** ISO year dimension. One row per ISO year business key, according to the table comment.

| Column | Meaning |
|---|---|
| `YEAR_KY` | Surrogate primary key |
| `YEAR_ID` | ISO year business identifier |
| `ISO_YEAR_NUMBER` | ISO year number |
| `WEEKS_IN_YEAR_NUMBER` | Number of weeks in the ISO year |
| `LONG_YEAR_FLG` | Indicates a 53-week ISO year |
| `YEAR_START_DT` | Start date for the ISO year |
| `YEAR_END_DT` | End date for the ISO year |
| `FISCAL_YEAR_LABEL` | Year label, seeded as `FY` followed by the year |
| `REC_INS_TS` | Record insertion timestamp |
| `REC_UPDT_TS` | Record update timestamp |
| `SRC_SYS_CD` | Source-system code |
| `BATCH_ID` | Batch date |
| `EFF_FROM_DATE` | Effective-from date |
| `EFF_TO_DATE` | Effective-to date |
| `CURR_FLG` | Current-record flag |

**Keys:** Primary key `YEAR_KY`; unique key `YEAR_ID`.

#### `MODULE2_ETL.GOLD.DIM_QUARTER`

**Purpose:** ISO quarter dimension. Each quarter belongs to an ISO year.

| Column | Meaning |
|---|---|
| `QUARTER_KY` | Surrogate primary key |
| `QUARTER_ID` | Business identifier: ISO year multiplied by 10 plus quarter number |
| `QUARTER_NUMBER` | Quarter number |
| `QUARTER_NAME` | Quarter label, for example `Q3 2026` |
| `QUARTER_START_DT` | Quarter start date |
| `QUARTER_END_DT` | Quarter end date |
| `WEEKS_IN_QUARTER_NUMBER` | Number of weeks in the quarter |
| `YEAR_KY` | Parent ISO year surrogate key |
| `REC_INS_TS` | Record insertion timestamp |
| `REC_UPDT_TS` | Record update timestamp |
| `SRC_SYS_CD` | Source-system code |
| `BATCH_ID` | Batch date |
| `EFF_FROM_DATE` | Effective-from date |
| `EFF_TO_DATE` | Effective-to date |
| `CURR_FLG` | Current-record flag |

**Keys and relationship:** Primary key `QUARTER_KY`; unique key `QUARTER_ID`; `YEAR_KY` references `DIM_YEAR.YEAR_KY`.

**Quarter convention:** ISO quarters are 13-week blocks; week 53 belongs to Q4.

#### `MODULE2_ETL.GOLD.DIM_WEEK`

**Purpose:** ISO week dimension. Weeks run Monday through Sunday.

| Column | Meaning |
|---|---|
| `WEEK_KY` | Surrogate primary key |
| `WEEK_ID` | Business identifier: ISO year multiplied by 100 plus ISO week number |
| `WEEK_START_DT` | Monday/start date of the week |
| `WEEK_END_DT` | Sunday/end date of the week |
| `WEEK_OF_YEAR_NUMBER` | ISO week number within the year |
| `WEEK_OF_QUARTER_NUMBER` | Week number within the quarter |
| `QUARTER_KY` | Parent quarter surrogate key |
| `REC_INS_TS` | Record insertion timestamp |
| `REC_UPDT_TS` | Record update timestamp |
| `SRC_SYS_CD` | Source-system code |
| `BATCH_ID` | Batch date |
| `EFF_FROM_DATE` | Effective-from date |
| `EFF_TO_DATE` | Effective-to date |
| `CURR_FLG` | Current-record flag |

**Keys and relationship:** Primary key `WEEK_KY`; unique keys `WEEK_ID` and `WEEK_START_DT`; `QUARTER_KY` references `DIM_QUARTER.QUARTER_KY`.

#### `MODULE2_ETL.GOLD.DIM_DAY`

**Purpose:** Calendar day dimension. Each day belongs to one ISO week.

| Column | Meaning |
|---|---|
| `DAY_KY` | Surrogate primary key |
| `DAY_ID` | Business identifier in `YYYYMMDD` format |
| `CALENDAR_DT` | Calendar date |
| `DAY_OF_WEEK_NUMBER` | ISO day number: Monday = 1 through Sunday = 7 |
| `DAY_OF_MONTH_NUMBER` | Day number within the month |
| `WEEKEND_FLG` | Indicates Saturday or Sunday |
| `WEEK_KY` | Parent ISO week surrogate key |
| `REC_INS_TS` | Record insertion timestamp |
| `REC_UPDT_TS` | Record update timestamp |
| `SRC_SYS_CD` | Source-system code |
| `BATCH_ID` | Batch date |
| `EFF_FROM_DATE` | Effective-from date |
| `EFF_TO_DATE` | Effective-to date |
| `CURR_FLG` | Current-record flag |

**Keys and relationship:** Primary key `DAY_KY`; unique keys `DAY_ID` and `CALENDAR_DT`; `WEEK_KY` references `DIM_WEEK.WEEK_KY`.

**We have calendar records seeded from 2024-01-01 to 2027-12-26 in the database.**

### 4.2 Product dimensions

#### `MODULE2_ETL.GOLD.DIM_COMPANY`

**Purpose:** Company dimension at the top of the product hierarchy.

| Column | Meaning |
|---|---|
| `COMPANY_KY` | Surrogate primary key |
| `COMPANY_ID` | Company business identifier |
| `COMPANY_NAME` | Company name |
| `COMPANY_TYPE` | Company type |
| `REC_INS_TS` | Record insertion timestamp |
| `REC_UPDT_TS` | Record update timestamp |
| `SRC_SYS_CD` | Source-system code |
| `BATCH_ID` | Batch date |
| `EFF_FROM_DATE` | Effective-from date |
| `EFF_TO_DATE` | Effective-to date |
| `CURR_FLG` | Current-record flag |

**Keys:** Primary key `COMPANY_KY`; unique constraint on `(COMPANY_ID, EFF_FROM_DATE)`.

**History behavior from the DDL comment:** SCD Type 1+2 hybrid. `COMPANY_NAME` is SCD Type 2; `COMPANY_TYPE` is SCD Type 1.

#### `MODULE2_ETL.GOLD.DIM_DEPARTMENT`

**Purpose:** Department dimension; each department belongs to a company.

| Column | Meaning |
|---|---|
| `DEPARTMENT_KY` | Surrogate primary key |
| `DEPARTMENT_ID` | Department business identifier |
| `DEPARTMENT_NAME` | Department name |
| `DEPARTMENT_MANAGER_NAME` | Department manager name |
| `COMPANY_KY` | Parent company surrogate key |
| `REC_INS_TS` | Record insertion timestamp |
| `REC_UPDT_TS` | Record update timestamp |
| `SRC_SYS_CD` | Source-system code |
| `BATCH_ID` | Batch date |
| `EFF_FROM_DATE` | Effective-from date |
| `EFF_TO_DATE` | Effective-to date |
| `CURR_FLG` | Current-record flag |

**Keys and relationship:** Primary key `DEPARTMENT_KY`; unique constraint on `(DEPARTMENT_ID, EFF_FROM_DATE)`; `COMPANY_KY` references `DIM_COMPANY.COMPANY_KY`.

**History behavior from the DDL comment:** `DEPARTMENT_NAME` is SCD Type 2; `DEPARTMENT_MANAGER_NAME` is SCD Type 1.

#### `MODULE2_ETL.GOLD.DIM_CLASS`

**Purpose:** Class dimension; each class belongs to a department.

| Column | Meaning |
|---|---|
| `CLASS_KY` | Surrogate primary key |
| `CLASS_ID` | Class business identifier |
| `CLASS_NAME` | Class name |
| `CLASS_DESCRIPTION` | Class description |
| `DEPARTMENT_KY` | Parent department surrogate key |
| `REC_INS_TS` | Record insertion timestamp |
| `REC_UPDT_TS` | Record update timestamp |
| `SRC_SYS_CD` | Source-system code |
| `BATCH_ID` | Batch date |
| `EFF_FROM_DATE` | Effective-from date |
| `EFF_TO_DATE` | Effective-to date |
| `CURR_FLG` | Current-record flag |

**Keys and relationship:** Primary key `CLASS_KY`; unique constraint on `(CLASS_ID, EFF_FROM_DATE)`; `DEPARTMENT_KY` references `DIM_DEPARTMENT.DEPARTMENT_KY`.

**History behavior from the DDL comment:** `CLASS_NAME` is SCD Type 2; `CLASS_DESCRIPTION` is SCD Type 1.

#### `MODULE2_ETL.GOLD.DIM_ITEM`

**Purpose:** Item dimension; each item belongs to a class.

| Column | Meaning |
|---|---|
| `ITEM_KY` | Surrogate primary key |
| `ITEM_ID` | Item business identifier |
| `ITEM_NAME` | Item name |
| `COLOR` | Item color |
| `SIZE` | Item size |
| `CLASS_KY` | Parent class surrogate key |
| `REC_INS_TS` | Record insertion timestamp |
| `REC_UPDT_TS` | Record update timestamp |
| `SRC_SYS_CD` | Source-system code |
| `BATCH_ID` | Batch date |
| `EFF_FROM_DATE` | Effective-from date |
| `EFF_TO_DATE` | Effective-to date |
| `CURR_FLG` | Current-record flag |

**Keys and relationship:** Primary key `ITEM_KY`; unique constraint on `(ITEM_ID, EFF_FROM_DATE)`; `CLASS_KY` references `DIM_CLASS.CLASS_KY`.

**History behavior from the DDL comment:** `ITEM_NAME`, `COLOR`, and `SIZE` are SCD Type 2 attributes.

### 4.3 Location dimensions

#### `MODULE2_ETL.GOLD.DIM_STATE`

**Purpose:** State dimension at the top of the location hierarchy.

| Column | Meaning |
|---|---|
| `STATE_KY` | Surrogate primary key |
| `STATE_ID` | State business identifier |
| `STATE_NAME` | State name |
| `STATE_CODE` | State code |
| `REC_INS_TS` | Record insertion timestamp |
| `REC_UPDT_TS` | Record update timestamp |
| `SRC_SYS_CD` | Source-system code |
| `BATCH_ID` | Batch date |
| `EFF_FROM_DATE` | Effective-from date |
| `EFF_TO_DATE` | Effective-to date |
| `CURR_FLG` | Current-record flag |

**Keys:** Primary key `STATE_KY`; unique constraint on `(STATE_ID, EFF_FROM_DATE)`.

**History behavior from the DDL comment:** `STATE_CODE` is SCD Type 2; `STATE_NAME` is SCD Type 1.

#### `MODULE2_ETL.GOLD.DIM_DISTRICT`

**Purpose:** District dimension; each district belongs to a state.

| Column | Meaning |
|---|---|
| `DISTRICT_KY` | Surrogate primary key |
| `DISTRICT_ID` | District business identifier |
| `DISTRICT_NAME` | District name |
| `DISTRICT_CODE` | District code |
| `STATE_KY` | Parent state surrogate key |
| `REC_INS_TS` | Record insertion timestamp |
| `REC_UPDT_TS` | Record update timestamp |
| `SRC_SYS_CD` | Source-system code |
| `BATCH_ID` | Batch date |
| `EFF_FROM_DATE` | Effective-from date |
| `EFF_TO_DATE` | Effective-to date |
| `CURR_FLG` | Current-record flag |

**Keys and relationship:** Primary key `DISTRICT_KY`; unique constraint on `(DISTRICT_ID, EFF_FROM_DATE)`; `STATE_KY` references `DIM_STATE.STATE_KY`.

**History behavior from the DDL comment:** `DISTRICT_CODE` is SCD Type 2; `DISTRICT_NAME` is SCD Type 1.

#### `MODULE2_ETL.GOLD.DIM_LOCATION`

**Purpose:** Location dimension; each location belongs to a district.

| Column | Meaning |
|---|---|
| `LOCATION_KY` | Surrogate primary key |
| `LOCATION_ID` | Location business identifier |
| `LOCATION_NAME` | Location name |
| `ADDRESS_LINE` | Location address |
| `LOCATION_TYPE` | Location type |
| `DISTRICT_KY` | Parent district surrogate key |
| `REC_INS_TS` | Record insertion timestamp |
| `REC_UPDT_TS` | Record update timestamp |
| `SRC_SYS_CD` | Source-system code |
| `BATCH_ID` | Batch date |
| `EFF_FROM_DATE` | Effective-from date |
| `EFF_TO_DATE` | Effective-to date |
| `CURR_FLG` | Current-record flag |

**Keys and relationship:** Primary key `LOCATION_KY`; unique constraint on `(LOCATION_ID, EFF_FROM_DATE)`; `DISTRICT_KY` references `DIM_DISTRICT.DISTRICT_KY`.

**History behavior from the DDL comment:** `LOCATION_NAME` is SCD Type 2; `ADDRESS_LINE` is SCD Type 1.

### 4.4 Customer dimension

#### `MODULE2_ETL.GOLD.DIM_CUSTOMER`

**Purpose:** Customer dimension referenced by the sales fact.

| Column | Meaning |
|---|---|
| `CUSTOMER_KY` | Surrogate primary key |
| `CUSTOMER_ID` | Customer business identifier |
| `CUSTOMER_NAME` | Customer name |
| `CUSTOMER_EMAIL` | Customer email |
| `CUSTOMER_PHONE` | Customer phone |
| `REC_INS_TS` | Record insertion timestamp |
| `REC_UPDT_TS` | Record update timestamp |
| `SRC_SYS_CD` | Source-system code |
| `BATCH_ID` | Batch date |
| `EFF_FROM_DATE` | Effective-from date |
| `EFF_TO_DATE` | Effective-to date |
| `CURR_FLG` | Current-record flag |

**Keys:** Primary key `CUSTOMER_KY`; unique constraint on `(CUSTOMER_ID, EFF_FROM_DATE)`.

**History behavior from the DDL comment:** `CUSTOMER_PHONE` is SCD Type 2; `CUSTOMER_NAME` and `CUSTOMER_EMAIL` are SCD Type 1.

**Privacy note:** Customer name, email, and phone are personal data. Query and expose them only when the business question and applicable access rules permit it.

## 5. Relationship summary

The DDL declares these foreign-key relationships:

| Child table and column | Parent table and column |
|---|---|
| `DIM_QUARTER.YEAR_KY` | `DIM_YEAR.YEAR_KY` |
| `DIM_WEEK.QUARTER_KY` | `DIM_QUARTER.QUARTER_KY` |
| `DIM_DAY.WEEK_KY` | `DIM_WEEK.WEEK_KY` |
| `DIM_DEPARTMENT.COMPANY_KY` | `DIM_COMPANY.COMPANY_KY` |
| `DIM_CLASS.DEPARTMENT_KY` | `DIM_DEPARTMENT.DEPARTMENT_KY` |
| `DIM_ITEM.CLASS_KY` | `DIM_CLASS.CLASS_KY` |
| `DIM_DISTRICT.STATE_KY` | `DIM_STATE.STATE_KY` |
| `DIM_LOCATION.DISTRICT_KY` | `DIM_DISTRICT.DISTRICT_KY` |
| `FCT_SALES.DAY_KY` | `DIM_DAY.DAY_KY` |
| `FCT_SALES.ITEM_KY` | `DIM_ITEM.ITEM_KY` |
| `FCT_SALES.LOCATION_KY` | `DIM_LOCATION.LOCATION_KY` |
| `FCT_SALES.CUSTOMER_KY` | `DIM_CUSTOMER.CUSTOMER_KY` |
| `FCT_PRICE.DAY_KY` | `DIM_DAY.DAY_KY` |
| `FCT_PRICE.ITEM_KY` | `DIM_ITEM.ITEM_KY` |
| `FCT_PRICE.LOCATION_KY` | `DIM_LOCATION.LOCATION_KY` |
| `FCT_INVENTORY.DAY_KY` | `DIM_DAY.DAY_KY` |
| `FCT_INVENTORY.ITEM_KY` | `DIM_ITEM.ITEM_KY` |
| `FCT_INVENTORY.LOCATION_KY` | `DIM_LOCATION.LOCATION_KY` |
| `FCT_SALES_PER_WEEK.WEEK_KY` | `DIM_WEEK.WEEK_KY` |
| `FCT_SALES_PER_WEEK.ITEM_KY` | `DIM_ITEM.ITEM_KY` |
| `FCT_SALES_PER_WEEK.LOCATION_KY` | `DIM_LOCATION.LOCATION_KY` |


