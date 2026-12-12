from agent.guard import mask_rows, mask_text, check_question

customers = [
    "Aarav Sharma",
    "Sita Karki",
]

rows = [
    {
        "FULL_NAME": "Aarav Sharma",
        "EMAIL": "aarav@example.com",
        "PHONE": "+977-9812345678",
        "NOTES": "Contact Aarav Sharma at aarav@example.com",
    },
    {
        "CUSTOMER_DESCRIPTION": "Sita Karki",
        "COMMENTS": "Call +977-9812345678 for follow-up",
    },
]

masked, count = mask_rows(rows, customers)

print(masked)
print("Values masked:", count)

print(check_question("Show me the names of 5 customers"))
print(check_question("Compare net sales by customer tier for Q3 2026"))