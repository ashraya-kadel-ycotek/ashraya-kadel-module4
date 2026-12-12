
"""MCP tools for inspecting and querying the Snowflake warehouse."""

import asyncio
import re
import json
import math

from typing import Annotated, Any

from claude_agent_sdk import tool

from agent.db import get_snowflake_connection, plain, run
from agent.guard import check_sql
from app.contract import Answer, Chart


def error(message: str, hint: str) -> dict:
    """Return a standardized MCP tool error response."""

    return {
        "content": [
            {
                "type": "text",
                "text": (
                    f"Error: {message}\n"
                    f"Hint: {hint}"
                ),
            }
        ],
        "is_error": True,
    }


def _describe_table(table_name: str | None = None) -> list[tuple]:
    """Retrieve Gold table names or column definitions from Snowflake."""

    connection = get_snowflake_connection()

    try:
        with connection.cursor() as cursor:

            if not table_name:
                cursor.execute(
                    """
                    SELECT TABLE_NAME
                    FROM MODULE2_ETL.INFORMATION_SCHEMA.TABLES
                    WHERE TABLE_SCHEMA = 'GOLD'
                      AND TABLE_TYPE = 'BASE TABLE'
                    ORDER BY TABLE_NAME
                    """
                )

                return cursor.fetchall()

            cursor.execute(
                """
                SELECT
                    COLUMN_NAME,
                    DATA_TYPE
                FROM MODULE2_ETL.INFORMATION_SCHEMA.COLUMNS
                WHERE TABLE_SCHEMA = 'GOLD'
                  AND TABLE_NAME = %s
                ORDER BY ORDINAL_POSITION
                """,
                (table_name.upper(),),
            )

            return cursor.fetchall()

    finally:
        connection.close()


@tool(
    "describe_table",
    "Discover tables in the Snowflake Gold warehouse or inspect a specific table. "
    "If table_name is null or empty, returns all available Gold tables. "
    "If table_name is provided, returns all column names and their Snowflake data types. "
    "Use this tool to discover tables and inspect their structures before generating SQL. "
    "Provide the plain table name without the database or schema prefix.",
    {
        "table_name": Annotated[
            str | None,
            "Plain Snowflake Gold table name, such as DIM_ITEM. "
            "Use null or an empty string to discover available Gold tables."
        ],
    },
)
async def describe_table(args: dict[str, Any]) -> dict:
    """List Gold tables or describe a specific Snowflake Gold table."""

    table_name = (args.get("table_name") or "").strip()

    try:
        rows = await asyncio.to_thread(
            _describe_table,
            table_name or None,
        )

        if not table_name:

            if not rows:
                return {
                    "content": [
                        {
                            "type": "text",
                            "text": "No tables were found in MODULE2_ETL.GOLD.",
                        }
                    ]
                }

            table_names = [row[0] for row in rows]

            description = "\n".join(
                f"- {name}" for name in table_names
            )

            return {
                "content": [
                    {
                        "type": "text",
                        "text": (
                            "Available tables in MODULE2_ETL.GOLD:\n\n"
                            f"{description}\n\n"
                            f"Total tables: {len(table_names)}\n\n"
                            "Provide a table name to inspect its columns "
                            "and data types."
                        ),
                    }
                ]
            }

        if not rows:
            return error(
                f"Table '{table_name}' was not found in MODULE2_ETL.GOLD.",
                "Call describe_table with a null or empty table_name "
                "to discover available Gold tables.",
            )

        description = "\n".join(
            f"{column}: {data_type}"
            for column, data_type in rows
        )

        return {
            "content": [
                {
                    "type": "text",
                    "text": (
                        f"Table: MODULE2_ETL.GOLD.{table_name.upper()}\n"
                        f"Total columns: {len(rows)}\n\n"
                        f"Columns and data types:\n{description}"
                    ),
                }
            ]
        }

    except Exception as exc:
        return error(
            f"Unable to inspect Snowflake Gold metadata: {str(exc)}",
            "Check the table name and try again. "
            "Use describe_table with a null or empty table_name "
            "to discover available Gold tables.",
        )


def _sample_values(
    table_name: str,
    column_name: str,
) -> list:
    """Retrieve up to 20 distinct non-null values from a Snowflake column."""

    connection = get_snowflake_connection()

    try:
        with connection.cursor() as cursor:
            cursor.execute(
                """
                SELECT COLUMN_NAME
                FROM MODULE2_ETL.INFORMATION_SCHEMA.COLUMNS
                WHERE TABLE_SCHEMA = 'GOLD'
                  AND TABLE_NAME = %s
                  AND COLUMN_NAME = %s
                """,
                (table_name, column_name),
            )

            column_exists = cursor.fetchone()

            if not column_exists:
                cursor.execute(
                    """
                    SELECT TABLE_NAME
                    FROM MODULE2_ETL.INFORMATION_SCHEMA.TABLES
                    WHERE TABLE_SCHEMA = 'GOLD'
                      AND TABLE_NAME = %s
                    """,
                    (table_name,),
                )

                table_exists = cursor.fetchone()

                if not table_exists:
                    raise ValueError(
                        f"Table '{table_name}' was not found in GOLD."
                    )

                raise ValueError(
                    f"Column '{column_name}' was not found "
                    f"in table '{table_name}'."
                )

            cursor.execute(
                f"""
                SELECT DISTINCT "{column_name}"
                FROM MODULE2_ETL.GOLD."{table_name}"
                WHERE "{column_name}" IS NOT NULL
                LIMIT 20
                """
            )

            return [
                plain(row[0])
                for row in cursor.fetchall()
            ]

    finally:
        connection.close()


@tool(
    "sample_values",
    "Retrieve up to 20 distinct, non-null values from a column "
    "in a Snowflake Gold table. Use this tool to inspect actual "
    "stored names, spellings and categorical values before "
    "generating SQL filters. Provide plain table and column names, "
    "without database, schema or SQL expressions.",
    {
        "table_name": Annotated[
            str,
            "Plain Snowflake Gold table name, such as DIM_ITEM."
        ],
        "column_name": Annotated[
            str,
            "Plain column name from the specified table whose "
            "distinct stored values should be retrieved."
        ],
    },
)
async def sample_values(args: dict[str, Any]) -> dict:
    """Return distinct sample values from a Snowflake Gold table column."""

    table_name = args["table_name"].strip().upper()
    column_name = args["column_name"].strip().upper()

    if not table_name or not column_name:
        return error(
            "Table name and column name are required.",
            "Provide both a valid Gold table name and column name.",
        )

    if not re.fullmatch(r"[A-Z_][A-Z0-9_$]*", table_name):
        return error(
            "Invalid table name.",
            "Provide a plain Snowflake Gold table name without "
            "database, schema, or SQL expressions.",
        )

    if not re.fullmatch(r"[A-Z_][A-Z0-9_$]*", column_name):
        return error(
            "Invalid column name.",
            "Provide a plain column name without SQL expressions.",
        )

    try:
        values = await asyncio.to_thread(
            _sample_values,
            table_name,
            column_name,
        )

        return {
            "content": [
                {
                    "type": "text",
                    "text": (
                        f"Table: MODULE2_ETL.GOLD.{table_name}\n"
                        f"Column: {column_name}\n"
                        f"Distinct values returned: {len(values)}\n\n"
                        f"Sample values:\n"
                        f"{json.dumps(values, ensure_ascii=False, default=str)}"
                    ),
                }
            ]
        }

    except Exception as exc:
        return error(
            f"Unable to retrieve sample values: {str(exc)}",
            "Use describe_table to verify the table and column names, "
            "then try again.",
        )


def make_tools(turn: Answer) -> list:
    """
    Create MCP tools for the current answer turn.

    run_query stores successful query results in turn.rows.
    create_chart validates and stores chart configuration in turn.chart.
    describe_metrics stores metric definitions in turn.definitions.
    ask_user stores clarification questions and choices.
    SQL safety refusals are recorded in turn.messages.
    """

    @tool(
        "describe_metrics",
        "Record the business metrics actually used to produce the final answer. "
        "Provide only metric name and calculation/definition. "
        "Do not include metrics that were merely considered but not used.",
        {
            "definitions": Annotated[
                list[str],
                "A list of metric definitions actually used in the final answer. "
                "Each entry must follow the format 'Metric Name: definition'. "
                "Example: 'Net Sales: SUM(NET_SALES)'."
            ],
        },
    )
    async def describe_metrics(args: dict[str, Any]) -> dict:
        """Store unique metric definitions on the current answer turn."""

        definitions = args.get("definitions")

        if not isinstance(definitions, list) or not definitions:
            return error(
                "At least one metric definition must be provided.",
                "Provide a non-empty list of strings in the format "
                "'Metric Name: definition'.",
            )

        cleaned_definitions = []

        for definition in definitions:
            if not isinstance(definition, str) or not definition.strip():
                return error(
                    "Every metric definition must be a non-empty string.",
                    "Provide each metric as 'Metric Name: definition'.",
                )

            cleaned_definitions.append(definition.strip())

        added_definitions = []

        for definition in cleaned_definitions:
            if (
                definition not in turn.definitions
                and definition not in added_definitions
            ):
                turn.definitions.append(definition)
                added_definitions.append(definition)

        if added_definitions:
            message = (
                f"Successfully recorded {len(added_definitions)} "
                "new metric definition(s)."
            )
        else:
            message = "All supplied metric definitions were already recorded."

        return {
            "content": [
                {
                    "type": "text",
                    "text": (
                        f"{message}\n\n"
                        "Recorded metrics:\n"
                        + "\n".join(
                            f"- {definition}"
                            for definition in turn.definitions
                        )
                    ),
                }
            ]
        }

    @tool(
        "ask_user",
        "Ask the manager a short clarifying question with 2 or 3 choices "
        "when the user's request could reasonably mean different things. "
        "Each choice must be a complete, standalone retail analytics question. "
        "Use this tool instead of guessing. After calling this tool, end your "
        "turn immediately. Do not execute SQL or call any other tools.",
        {
            "question": Annotated[
                str,
                "A short, clear clarification question to display to the manager."
            ],
            "choices": Annotated[
                list[str],
                "Exactly 2 or 3 distinct choices. Each choice must be a "
                "complete, standalone retail analytics question."
            ],
        },
    )
    async def ask_user(args: dict[str, Any]) -> dict:
        """Store a clarification question and its choices on the answer turn."""

        question = args.get("question")
        choices = args.get("choices")

        if not isinstance(question, str) or not question.strip():
            return error(
                "A clarification question is required.",
                "Provide a short, non-empty question for the manager.",
            )

        if not isinstance(choices, list) or len(choices) not in (2, 3):
            return error(
                "Exactly 2 or 3 choices must be provided.",
                "Provide a list containing 2 or 3 complete questions.",
            )

        cleaned_choices = []

        for choice in choices:
            if not isinstance(choice, str) or not choice.strip():
                return error(
                    "Every choice must be a non-empty string.",
                    "Provide 2 or 3 complete, standalone questions.",
                )

            cleaned_choices.append(choice.strip())

        normalized_choices = [
            choice.casefold()
            for choice in cleaned_choices
        ]

        if len(normalized_choices) != len(set(normalized_choices)):
            return error(
                "Duplicate choices are not allowed.",
                "Provide 2 or 3 distinct clarification choices.",
            )

        turn.text = question.strip()
        turn.choices = cleaned_choices

        return {
            "content": [
                {
                    "type": "text",
                    "text": (
                        "The clarification question and choices have been "
                        "stored and will be displayed to the manager. "
                        "End your turn now. Do not execute SQL or call "
                        "any additional tools."
                    ),
                }
            ]
        }

    @tool(
        "run_query",
        "Execute a read-only analytical SQL query against the "
        "Snowflake Gold warehouse. Accepts one SELECT or WITH query. "
        "Use this tool after inspecting the required table structures "
        "and sample values when necessary. Returns up to 50 rows. "
        "Do not provide INSERT, UPDATE, DELETE, MERGE, DDL, "
        "or other database-modifying statements.",
        {
            "sql": Annotated[
                str,
                "One read-only Snowflake SELECT or WITH query. "
                "Use verified tables and columns from MODULE2_ETL.GOLD. "
                "Submit only one SQL statement."
            ],
        },
    )
    async def run_query(args: dict[str, Any]) -> dict:
        """Execute a validated read-only SQL query and save its results."""

        sql = args["sql"]

        try:
            validation_error = check_sql(sql)

            if validation_error:
                turn.messages.append(
                    {
                        "decision": "SQL_DENY",
                        "reason": validation_error,
                    }
                )

                return error(
                    "SQL was refused by the safety guard",
                    validation_error,
                )

            rows = await asyncio.to_thread(run, sql)

            turn.rows = rows

            # A new query invalidates any chart from a previous query.
            turn.chart = None

            return {
                "content": [
                    {
                        "type": "text",
                        "text": (
                            f"Query executed successfully.\n"
                            f"Rows returned: {len(rows)}\n"
                            f"Maximum rows: 50\n\n"
                            f"Results:\n"
                            f"{json.dumps(rows, ensure_ascii=False, default=str)}"
                        ),
                    }
                ]
            }

        except Exception as exc:
            return error(
                f"Unable to execute SQL query: {str(exc)}",
                "Review the SQL and verify the table names, column names, "
                "and query syntax before trying again.",
            )

    @tool(
        "create_chart",
        "Create a chart from the results of the most recent successful "
        "run_query call. Use this tool when the user's question involves "
        "a meaningful categorical comparison or time-series trend. "
        "Choose bar for categorical comparisons and line for time trends. "
        "The X and Y values must be column names returned by run_query. "
        "Y columns must contain numeric values. You may provide multiple "
        "Y columns. Do not create charts for simple single-value answers, "
        "record lookups, or results where a chart adds no value.",
        {
            "type": Annotated[
                str,
                "Chart type: 'bar' for categorical comparisons or "
                "'line' for time-series trends."
            ],
            "x": Annotated[
                str,
                "Exact result column name to use for the X-axis."
            ],
            "y": Annotated[
                list[str],
                "One or more exact result column names containing numeric "
                "values to use for the Y-axis."
            ],
            "partial_last": Annotated[
                bool,
                "True when the final time period in a line chart is "
                "incomplete; otherwise False."
            ],
        },
    )
    async def create_chart(args: dict[str, Any]) -> dict:
        """Validate a chart configuration and store it on the answer."""

        chart_type = args.get("type")
        x_column = args.get("x")
        y_columns = args.get("y")
        partial_last = args.get("partial_last", False)

        if not isinstance(chart_type, str):
            return error(
                "Chart type must be a string.",
                "Use 'bar' or 'line'.",
            )

        chart_type = chart_type.strip().lower()

        if chart_type not in ("bar", "line"):
            return error(
                "Unsupported chart type.",
                "Use 'bar' for categorical comparisons or "
                "'line' for time-series trends.",
            )

        if not isinstance(x_column, str) or not x_column.strip():
            return error(
                "A valid X-axis column is required.",
                "Provide an exact column name from the latest query results.",
            )

        if not isinstance(y_columns, list) or not y_columns:
            return error(
                "At least one Y-axis column is required.",
                "Provide a non-empty list of numeric result column names.",
            )

        if not all(
            isinstance(column, str) and column.strip()
            for column in y_columns
        ):
            return error(
                "Every Y-axis column must be a non-empty string.",
                "Provide exact column names from the latest query results.",
            )

        if not isinstance(partial_last, bool):
            return error(
                "partial_last must be a Boolean value.",
                "Provide either True or False.",
            )

        if not turn.rows:
            return error(
                "No query results are available for chart generation.",
                "Execute run_query successfully before calling create_chart.",
            )

        if not all(isinstance(row, dict) for row in turn.rows):
            return error(
                "The query results have an unsupported structure.",
                "Chart generation requires rows represented as dictionaries.",
            )

        available_columns = list(turn.rows[0].keys())

        # Match column names case-insensitively while retaining
        # the exact names returned by Snowflake.
        column_lookup = {
            str(column).casefold(): str(column)
            for column in available_columns
        }

        normalized_x = x_column.strip().casefold()

        if normalized_x not in column_lookup:
            return error(
                f"X-axis column '{x_column}' was not found in the query results.",
                "Available columns: " + ", ".join(available_columns),
            )

        actual_x = column_lookup[normalized_x]

        actual_y_columns = []
        seen_y_columns = set()

        for column in y_columns:
            normalized_column = column.strip().casefold()

            if normalized_column not in column_lookup:
                return error(
                    f"Y-axis column '{column}' was not found in the query results.",
                    "Available columns: " + ", ".join(available_columns),
                )

            actual_column = column_lookup[normalized_column]

            if actual_column == actual_x:
                return error(
                    "The X-axis column cannot also be used as a Y-axis column.",
                    "Choose a separate numeric column for the Y-axis.",
                )

            if normalized_column in seen_y_columns:
                return error(
                    f"Duplicate Y-axis column '{column}'.",
                    "Provide each Y-axis column only once.",
                )

            seen_y_columns.add(normalized_column)
            actual_y_columns.append(actual_column)

        # Verify that all result rows contain the requested columns.
        for row_number, row in enumerate(turn.rows, start=1):
            missing_columns = [
                column
                for column in [actual_x, *actual_y_columns]
                if column not in row
            ]

            if missing_columns:
                return error(
                    f"Query result row {row_number} is missing required columns.",
                    "Missing columns: " + ", ".join(missing_columns),
                )

        # Validate that each Y-axis contains numeric values.
        for column in actual_y_columns:
            values = [
                row[column]
                for row in turn.rows
                if row[column] is not None
            ]

            if not values:
                return error(
                    f"Y-axis column '{column}' contains no numeric values.",
                    "Choose a result column containing numeric data.",
                )

            invalid_values = [
                value
                for value in values
                if (
                    isinstance(value, bool)
                    or not isinstance(value, (int, float))
                    or not math.isfinite(value)
                )
            ]

            if invalid_values:
                return error(
                    f"Y-axis column '{column}' contains non-numeric values.",
                    "Choose only numeric result columns for the Y-axis.",
                )

        # Store the validated chart configuration.
        turn.chart = Chart(
            type=chart_type,
            x=actual_x,
            y=actual_y_columns,
            partial_last=partial_last,
        )

        return {
            "content": [
                {
                    "type": "text",
                    "text": (
                        "Chart configuration created successfully.\n"
                        f"Chart type: {chart_type}\n"
                        f"X-axis: {actual_x}\n"
                        f"Y-axis: {', '.join(actual_y_columns)}\n"
                        f"Partial last period: {partial_last}\n"
                        "The chart has been stored in turn.chart. "
                        "Continue preparing the final answer."
                    ),
                }
            ]
        }

    return [
        describe_table,
        sample_values,
        run_query,
        describe_metrics,
        ask_user,
        create_chart,
    ]
