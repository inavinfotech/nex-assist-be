from typing import Optional
from fastapi import Response
from sqlalchemy.orm import Query


def paginate_query(
    query: Query,
    response: Response,
    limit: Optional[int] = None,
    offset: int = 0,
):
    """Apply optional limit/offset pagination and set X-Total-Count header."""
    total = query.count()
    response.headers["X-Total-Count"] = str(total)

    if offset and offset > 0:
        query = query.offset(offset)
    if limit is not None and limit > 0:
        query = query.limit(limit)

    return query.all()

