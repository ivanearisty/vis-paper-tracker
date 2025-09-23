from __future__ import annotations

from dataclasses import dataclass
from typing import Any


@dataclass
class PaperRecord:
    title: str
    authors: str
    session: str
    award: str
    paper_type: str
    first_found_date: str | None
    last_checked_date: str | None
    urls: list[str]
    abstract: str
    source_type: str
    status: str


REQUIRED_KEYS: tuple[str, ...] = (
    "title",
    "authors",
    "session",
    "award",
    "paper_type",
    "first_found_date",
    "last_checked_date",
    "urls",
    "abstract",
    "source_type",
    "status",
)


def validate_data_shape(data: Any) -> dict[str, PaperRecord]:
    """Validate the raw JSON dict -> Dict[str, PaperRecord].

    Raises ValueError with details if shape or types do not match expectations.
    """
    errors: list[str] = []

    if not isinstance(data, dict):
        msg = f"Expected top-level dict, got {type(data).__name__}"
        raise ValueError(msg)

    result: dict[str, PaperRecord] = {}
    for k, v in data.items():
        if not isinstance(k, str):
            errors.append(f"Key type invalid: expected str, got {type(k).__name__}")
            continue
        if not isinstance(v, dict):
            errors.append(f"Value for '{k}' invalid: expected dict, got {type(v).__name__}")
            continue

        # Check required keys
        missing = [rk for rk in REQUIRED_KEYS if rk not in v]
        if missing:
            errors.append(f"'{k}': missing keys: {', '.join(missing)}")
            continue

        # Extract and type-check
        title = v["title"]
        authors = v["authors"]
        session = v["session"]
        award = v["award"]
        paper_type = v["paper_type"]
        first_found_date = v["first_found_date"]
        last_checked_date = v["last_checked_date"]
        urls = v["urls"]
        abstract = v["abstract"]
        source_type = v["source_type"]
        status = v["status"]

        # Basic type checks
        def _is_str_or_none(x: Any) -> bool:
            return x is None or isinstance(x, str)

        type_issues: list[str] = []
        if not isinstance(title, str):
            type_issues.append("title:str")
        if not isinstance(authors, str):
            type_issues.append("authors:str")
        if not isinstance(session, str):
            type_issues.append("session:str")
        if not isinstance(award, str):
            type_issues.append("award:str")
        if not isinstance(paper_type, str):
            type_issues.append("paper_type:str")
        if not _is_str_or_none(first_found_date):
            type_issues.append("first_found_date:str|None")
        if not _is_str_or_none(last_checked_date):
            type_issues.append("last_checked_date:str|None")
        if not isinstance(urls, list) or not all(isinstance(u, str) for u in urls):
            type_issues.append("urls:list[str]")
        if not isinstance(abstract, str):
            type_issues.append("abstract:str")
        if not isinstance(source_type, str):
            type_issues.append("source_type:str")
        if not isinstance(status, str):
            type_issues.append("status:str")

        if type_issues:
            errors.append(f"'{k}': invalid field types: {', '.join(type_issues)}")
            continue

        result[k] = PaperRecord(
            title=title,
            authors=authors,
            session=session,
            award=award,
            paper_type=paper_type,
            first_found_date=first_found_date,
            last_checked_date=last_checked_date,
            urls=urls,
            abstract=abstract,
            source_type=source_type,
            status=status,
        )

    if errors:
        raise ValueError("Invalid paper_index.json structure:\n- " + "\n- ".join(errors))

    return result


def build_structured_array(records: dict[str, PaperRecord]):
    """Build a numpy structured array from validated records.

    Returns a numpy.ndarray with named fields. Requires numpy to be installed.
    """
    try:
        import numpy as np
    except Exception as e:  # pragma: no cover
        msg = "numpy is required to build structured arrays"
        raise ImportError(msg) from e

    # Use object dtype to avoid truncation while keeping named fields
    dtype = [
        ("title", object),
        ("authors", object),
        ("session", object),
        ("award", object),
        ("paper_type", object),
        ("first_found_date", object),
        ("last_checked_date", object),
        ("urls", object),
        ("abstract", object),
        ("source_type", object),
        ("status", object),
    ]

    rows = []
    for rec in records.values():
        rows.append(
            (
                rec.title,
                rec.authors,
                rec.session,
                rec.award,
                rec.paper_type,
                rec.first_found_date,
                rec.last_checked_date,
                rec.urls,
                rec.abstract,
                rec.source_type,
                rec.status,
            ),
        )

    arr = np.array(rows, dtype=dtype)

    # Final shape check: 1D array of length N with all named fields present
    if arr.ndim != 1 or arr.dtype.names is None:
        msg = "Structured array build failed: unexpected numpy array shape"
        raise ValueError(msg)
    if tuple(arr.dtype.names) != tuple(n for n, _ in dtype):
        msg = "Structured array build failed: dtype names mismatch"
        raise ValueError(msg)

    return arr
