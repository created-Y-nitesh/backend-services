from math import ceil


def paginate(page: int, limit: int, total: int) -> dict:
    total_pages = ceil(total / limit) if limit > 0 else 0
    return {"page": page, "limit": limit, "total": total, "total_pages": total_pages,
            "has_next": page < total_pages, "has_prev": page > 1}
