import re

import sqlalchemy as sa
from sqlalchemy.dialects.mysql import TINYINT


TOKEN = re.compile(r"\s+|`(?:``|[^`])*`|'(?:''|\\.|[^'\\])*'|[A-Za-z_][A-Za-z_0-9]*|[0-9]+(?:\.[0-9]+)?|<>|!=|<=|>=|[(),=<>+*/%-]")


def check_tokens(expression):
    tokens = []
    position = 0
    while position < len(expression):
        match = TOKEN.match(expression, position)
        if match is None:
            return None
        value = match.group()
        position = match.end()
        if value.isspace():
            continue
        if value.startswith("`"):
            tokens.append(("word", value[1:-1].replace("``", "`").lower()))
        elif value.startswith("'"):
            tokens.append(("string", value))
        elif re.fullmatch(r"[A-Za-z_][A-Za-z_0-9]*", value):
            tokens.append(("word", value.lower()))
        else:
            tokens.append(("symbol", value))
    return tokens


def checks_equal(expected, observed):
    left = check_tokens(expected)
    right = check_tokens(observed)
    if left is None or right is None:
        return None
    return left == right


def default_value(value, declared=False):
    if value is None:
        return ("absent", None)
    if isinstance(value, sa.sql.elements.TextClause):
        value = value.text
    value = str(value)
    if value.upper() == "NULL":
        return ("sql_null", None)
    if len(value) >= 2 and value[0] == value[-1] == "'":
        return ("string", value[1:-1].replace("''", "'"))
    if re.fullmatch(r"-?[0-9]+(?:\.[0-9]+)?", value):
        return ("number", value)
    if declared and re.fullmatch(r"[A-Za-z_][A-Za-z_0-9]*", value) and value.upper() not in {"CURRENT_TIMESTAMP", "CURRENT_DATE", "CURRENT_TIME", "NOW", "TRUE", "FALSE"}:
        return ("string", value)
    return ("expression", value)


def column_type_equal(column, reflected_type, native_type, dialect):
    physical = native_type.lower()
    if isinstance(column.type, sa.Boolean):
        return physical == "tinyint(1)" and isinstance(reflected_type, TINYINT)
    if str(column.type.compile(dialect=dialect)).lower() != str(reflected_type).lower():
        return False
    if ("unsigned" in physical.split()) != bool(getattr(column.type, "unsigned", False)):
        return False
    if "zerofill" in physical.split():
        return False
    return True


def integer_display_width(column, native_type, dialect, server_version):
    if isinstance(column.type, sa.Boolean):
        return "not_applicable"
    compiled = str(column.type.compile(dialect=dialect)).lower()
    match = re.fullmatch(r"(tinyint|smallint|mediumint|int|integer|bigint)\(([0-9]+)\)(?: unsigned)?(?: zerofill)?", native_type.lower())
    if match is None:
        return "not_applicable"
    if not server_version.startswith("10.11.") or "mariadb" not in server_version.lower():
        return "unverified"
    native_kind = "integer" if match.group(1) == "int" else match.group(1)
    declared_kind = compiled.split("(", 1)[0].split(" ", 1)[0]
    if declared_kind != native_kind:
        return "mismatch"
    explicit_width = getattr(column.type, "display_width", None)
    if explicit_width is not None:
        return "match" if int(match.group(2)) == explicit_width else "mismatch"
    if "unsigned" in native_type.lower() or "zerofill" in native_type.lower():
        return "unverified"
    defaults = {"integer": 11, "bigint": 20}
    if declared_kind not in defaults or "(" in compiled:
        return "unverified"
    return "match" if int(match.group(2)) == defaults[declared_kind] else "mismatch"


def index_signature(rows):
    ordered = sorted(rows, key=lambda row: row[2])
    if not ordered or [row[2] for row in ordered] != list(range(1, len(ordered) + 1)):
        return None
    if any(len(row) < 10 or row[3] is None or row[5] is None or row[7] not in {"A", "D"} or row[8] != "NO" or row[9] not in {"", None} or row[5].upper() != ordered[0][5].upper() or row[6] != ordered[0][6] for row in ordered):
        return None
    return (tuple(row[3] for row in ordered), tuple(row[4] for row in ordered), not bool(ordered[0][6]), ordered[0][5].upper(), tuple(row[7] for row in ordered))
