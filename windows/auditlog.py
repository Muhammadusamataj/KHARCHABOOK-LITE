"""Read-only audit/activity log over existing append-only history.

This view never mutates data, never posts accounting, and never invents
information. It only reads rows already recorded in the history table.
"""

import re

import store


def _document_date(value, label):
    if not isinstance(value, str) or not re.fullmatch(r"\d{4}-\d{2}-\d{2}", value):
        raise store.Invalid(f"Enter a valid “{label}”.")
    try:
        __import__('datetime').date.fromisoformat(value)   # a real calendar date (not 2026-02-31)
    except ValueError:
        raise store.Invalid(f"Enter a valid “{label}”.") from None
    return value


def log(c, filters=None):
    filters = filters or {}
    from_date = _document_date(filters["from"], "from date") if filters.get("from") else None
    to_date = _document_date(filters["to"], "to date") if filters.get("to") else None
    if from_date and to_date and from_date > to_date:
        raise store.Invalid("From date must be on or before to date.")
    ledger_id = filters.get("ledger_id") or filters.get("ledger") or None
    if ledger_id and not store.get_ledger(c, ledger_id):
        raise store.Invalid("This register does not exist.")
    action = (filters.get("action") or "").strip() or None
    entity = (filters.get("entity") or "").strip() or None
    source = (filters.get("source") or "").strip() or None
    q = (filters.get("q") or "").strip().lower() or None
    try:
        limit = int(filters.get("limit") or 200)
    except Exception:
        limit = 200
    limit = max(1, min(limit, 500))
    before_id = filters.get("before")
    if before_id in ("", None):
        before_id = None
    else:
        try:
            before_id = int(before_id)
        except Exception:
            raise store.Invalid("Enter a valid history position.")

    sql = (
        "SELECT h.id,h.at,h.action,h.entity,h.entity_id,h.ledger_id,h.summary,h.source,h.batch,"
        " l.name AS ledger_name "
        "FROM history h LEFT JOIN ledgers l ON l.id=h.ledger_id WHERE 1=1"
    )
    params = []
    if ledger_id:
        sql += " AND h.ledger_id=?"
        params.append(ledger_id)
    if action:
        sql += " AND h.action=?"
        params.append(action)
    if entity:
        sql += " AND h.entity=?"
        params.append(entity)
    if source:
        sql += " AND h.source=?"
        params.append(source)
    if from_date:
        sql += " AND substr(h.at,1,10)>=?"
        params.append(from_date)
    if to_date:
        sql += " AND substr(h.at,1,10)<=?"
        params.append(to_date)
    if before_id is not None:
        sql += " AND h.id<?"
        params.append(before_id)
    if q:
        sql += (
            " AND (lower(h.summary) LIKE ? OR lower(ifnull(h.action,'')) LIKE ? "
            "OR lower(ifnull(h.entity,'')) LIKE ? OR lower(ifnull(h.source,'')) LIKE ?)"
        )
        like = "%" + q + "%"
        params.extend([like, like, like, like])
    sql += " ORDER BY h.id DESC LIMIT ?"
    params.append(limit)

    items = [dict(r) for r in c.execute(sql, params)]
    actions = [r[0] for r in c.execute("SELECT DISTINCT action FROM history ORDER BY action") if r[0]]
    entities = [r[0] for r in c.execute("SELECT DISTINCT entity FROM history ORDER BY entity") if r[0]]
    return {
        "items": items,
        "count": len(items),
        "filters": {
            "ledger_id": ledger_id,
            "action": action,
            "entity": entity,
            "source": source,
            "from": from_date,
            "to": to_date,
            "q": filters.get("q") or "",
            "limit": limit,
        },
        "actions": actions,
        "entities": entities,
        "next_before": items[-1]["id"] if len(items) == limit else None,
    }
