
"""Snowflake connection and query execution utilities."""

import os
from datetime import date, datetime, time
from decimal import Decimal

import snowflake.connector


MAX_ROWS = 50
QUERY_TIMEOUT_SECONDS = 10


def get_snowflake_connection():
    """Create and return a connection to the configured Snowflake warehouse."""

    connection_parameters = {
        "account": os.environ["SNOWFLAKE_ACCOUNT"],
        "user": os.environ["SNOWFLAKE_USER"],
        "password": os.environ["SNOWFLAKE_PASSWORD"],
        "warehouse": os.environ["SNOWFLAKE_WAREHOUSE"],
        "database": os.environ["SNOWFLAKE_DATABASE"],
        "schema": os.environ["SNOWFLAKE_SCHEMA"],
        "query_timeout": QUERY_TIMEOUT_SECONDS,
        "enable_server_session_keep_alive_auto_detection": True,
    }

    role = os.getenv("SNOWFLAKE_ROLE")

    if role:
        connection_parameters["role"] = role

    return snowflake.connector.connect(**connection_parameters)


def plain(value):
    """Convert Snowflake values into JSON-compatible Python values."""

    if isinstance(value, Decimal):
        if value == value.to_integral_value():
            return int(value)
        return float(value)

    if isinstance(value, (datetime, date, time)):
        return value.isoformat()

    if isinstance(value, bytes):
        return value.decode("utf-8", errors="replace")

    return value


def run(sql: str) -> list[dict]:
    """Execute a Snowflake query and return up to MAX_ROWS as dictionaries."""

    connection = get_snowflake_connection()

    try:
        with connection.cursor() as cursor:
            cursor.execute(sql)

            if cursor.description is None:
                return []

            columns = [column[0] for column in cursor.description]
            rows = cursor.fetchmany(MAX_ROWS)

            return [
                dict(zip(columns, map(plain, row)))
                for row in rows
            ]

    finally:
        connection.close()
