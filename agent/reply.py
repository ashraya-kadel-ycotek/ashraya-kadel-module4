from pydantic import BaseModel, Field

class SqlReply(BaseModel):
    """Hold a Query and what it computes, or a plain reply when no query is needed."""

    sql: str | None = None
    explanation: str | None=None
    reply: str | None = None
