
import asyncio

from agent.answer import write_report


async def main():

    question = "Summarise Q3 2026 sales by region."
    period = "Q3 2026"

    valid_rows = [
        {"quarter": "Q3 2026", "region": "Central", "net_sales": 170308035.15},
        {"quarter": "Q3 2026", "region": "West", "net_sales": 51288442.55},
        {"quarter": "Q3 2026", "region": "East", "net_sales": 36537624.85},
    ]

    wrong_period_rows = [
        {"quarter": "Q2 2026", "region": "Central", "net_sales": 150000000},
        {"quarter": "Q2 2026", "region": "West", "net_sales": 45000000},
    ]

    print("\nTEST 1: VALID DATA")
    print(await write_report(question, period, valid_rows))

    print("\nTEST 2: EMPTY DATA")
    print(await write_report(question, period, []))

    print("\nTEST 3: WRONG PERIOD")
    print(await write_report(question, period, wrong_period_rows))


if __name__ == "__main__":
    asyncio.run(main())
