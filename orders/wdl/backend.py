"""Safe backend & database adapter layer for YZED / WDL (Milestone M4).

Never exposes SQL or credentials to client-side JS.
Provides schema validation, parameterized SQLite operations (seed, add, edit, query),
and atomic transactions (tx) with automatic rollback on failure.
"""
import re
import sqlite3
from typing import Any, Dict, List, Optional, Protocol, Tuple

_IDENT = re.compile(r"^[A-Za-z_][A-Za-z0-9_]*$")
_TYPE_MAP = {
    "str": (str,),
    "int": (int,),
    "float": (int, float),
    "bool": (bool,),
}
_SQL_TYPES = {
    "str": "TEXT",
    "int": "INTEGER",
    "float": "REAL",
    "bool": "INTEGER",
}


def _check_ident(name: str, kind: str = "identifier") -> str:
    if not _IDENT.fullmatch(name):
        raise ValueError(f"Invalid {kind}: {name!r}")
    return name


def validate_row(schema: Dict[str, str], data: Dict[str, Any], partial: bool = False) -> Dict[str, Any]:
    """Validate a dict against a table schema {field: type_name}."""
    cleaned: Dict[str, Any] = {}
    for k, v in data.items():
        if k not in schema:
            raise ValueError(f"Unknown field {k!r}")
        expected = schema[k]
        py_types = _TYPE_MAP.get(expected)
        if py_types is None:
            raise ValueError(f"Unsupported schema type {expected!r} for field {k!r}")
        if expected == "int" and isinstance(v, bool):
            raise TypeError(f"Field {k!r} expects int, got bool")
        if not isinstance(v, py_types):
            raise TypeError(f"Field {k!r} expects {expected}, got {type(v).__name__}")
        cleaned[k] = int(v) if expected == "bool" else v
    if not partial:
        missing = [f for f in schema if f not in data]
        if missing:
            raise ValueError(f"Missing required field(s): {', '.join(missing)}")
    return cleaned


class DatabaseBridge(Protocol):
    """Formal bridge contract for user-owned databases or REST APIs."""

    def query(self, table: str, where: Optional[Dict[str, Any]] = None) -> List[Dict[str, Any]]: ...
    def add(self, table: str, data: Dict[str, Any]) -> int: ...
    def edit(self, table: str, row_id: int, data: Dict[str, Any]) -> int: ...
    def tx(self, ops: List[Tuple[str, str, tuple]]) -> List[Any]: ...


class SQLiteAdapter:
    """Parameterized SQLite adapter with schema validation and atomic transactions."""

    def __init__(self, db_path: str = ":memory:"):
        self.conn = sqlite3.connect(db_path)
        self.conn.row_factory = sqlite3.Row
        self.schemas: Dict[str, Dict[str, str]] = {}

    def register_table(self, table: str, schema: Dict[str, str]) -> None:
        _check_ident(table, "table")
        cols = ["id INTEGER PRIMARY KEY AUTOINCREMENT"]
        for col, typ in schema.items():
            _check_ident(col, "column")
            if typ not in _SQL_TYPES:
                raise ValueError(f"Unsupported type {typ!r}")
            cols.append(f"{col} {_SQL_TYPES[typ]} NOT NULL")
        self.conn.execute(f"CREATE TABLE IF NOT EXISTS {table} ({', '.join(cols)})")
        self.conn.commit()
        self.schemas[table] = dict(schema)

    def _schema(self, table: str) -> Dict[str, str]:
        if table not in self.schemas:
            raise KeyError(f"Unregistered table {table!r}")
        return self.schemas[table]

    def seed(self, table: str, rows: List[Dict[str, Any]]) -> int:
        schema = self._schema(table)
        count = self.conn.execute(f"SELECT COUNT(*) FROM {table}").fetchone()[0]
        if count > 0:
            return 0
        for row in rows:
            self.add(table, row, _commit=False)
        self.conn.commit()
        return len(rows)

    def add(self, table: str, data: Dict[str, Any], _commit: bool = True) -> int:
        schema = self._schema(table)
        cleaned = validate_row(schema, data, partial=False)
        cols = list(cleaned.keys())
        placeholders = ", ".join("?" for _ in cols)
        cur = self.conn.execute(
            f"INSERT INTO {table} ({', '.join(cols)}) VALUES ({placeholders})",
            [cleaned[c] for c in cols],
        )
        if _commit:
            self.conn.commit()
        return int(cur.lastrowid)

    def edit(self, table: str, row_id: int, data: Dict[str, Any], _commit: bool = True) -> int:
        schema = self._schema(table)
        cleaned = validate_row(schema, data, partial=True)
        if not cleaned:
            return 0
        sets = ", ".join(f"{c} = ?" for c in cleaned)
        vals = list(cleaned.values()) + [row_id]
        cur = self.conn.execute(f"UPDATE {table} SET {sets} WHERE id = ?", vals)
        if _commit:
            self.conn.commit()
        return cur.rowcount

    def query(self, table: str, where: Optional[Dict[str, Any]] = None) -> List[Dict[str, Any]]:
        schema = self._schema(table)
        sql = f"SELECT * FROM {table}"
        params: List[Any] = []
        if where:
            cleaned = validate_row(schema, where, partial=True)
            clauses = [f"{c} = ?" for c in cleaned]
            sql += " WHERE " + " AND ".join(clauses)
            params = list(cleaned.values())
        rows = self.conn.execute(sql, params).fetchall()
        return [dict(r) for r in rows]

    def tx(self, ops: List[Tuple[str, str, tuple]]) -> List[Any]:
        """Execute ('add'|'edit', table, args) atomically; rollback on any error."""
        results: List[Any] = []
        try:
            self.conn.execute("BEGIN")
            for op, table, args in ops:
                if op == "add":
                    results.append(self.add(table, args[0], _commit=False))
                elif op == "edit":
                    results.append(self.edit(table, args[0], args[1], _commit=False))
                else:
                    raise ValueError(f"Unsupported tx op: {op!r}")
            self.conn.commit()
            return results
        except Exception:
            self.conn.rollback()
            raise

    def close(self) -> None:
        self.conn.close()


class HttpBridge:
    """Zero-dependency HTTP/JSON implementation of DatabaseBridge.

    Connects YZED to any user-owned REST backend without exposing SQL in client JS.
    """

    def __init__(self, base_url: str, timeout: float = 10.0, headers: Optional[Dict[str, str]] = None):
        self.base_url = base_url.rstrip("/")
        self.timeout = timeout
        self.headers = dict(headers or {})

    def _post(self, endpoint: str, payload: Dict[str, Any]) -> Any:
        import json
        import urllib.request

        data = json.dumps(payload).encode("utf-8")
        req = urllib.request.Request(
            f"{self.base_url}{endpoint}",
            data=data,
            headers={"Content-Type": "application/json", **self.headers},
            method="POST",
        )
        with urllib.request.urlopen(req, timeout=self.timeout) as resp:
            return json.loads(resp.read().decode("utf-8"))

    def query(self, table: str, where: Optional[Dict[str, Any]] = None) -> List[Dict[str, Any]]:
        return self._post("/query", {"table": table, "where": where or {}})

    def add(self, table: str, data: Dict[str, Any]) -> int:
        return int(self._post("/add", {"table": table, "data": data})["id"])

    def edit(self, table: str, row_id: int, data: Dict[str, Any]) -> int:
        return int(self._post("/edit", {"table": table, "id": row_id, "data": data})["updated"])

    def tx(self, ops: List[Tuple[str, str, tuple]]) -> List[Any]:
        return self._post("/tx", {"ops": [{"op": o, "table": t, "args": list(a)} for o, t, a in ops]})
