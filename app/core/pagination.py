from fastapi import HTTPException


def query_integer(request, name, *, default, maximum, invalid="default", max_digits=32):
    values = request.query_params.getlist(name)
    if not values:
        return default
    raw = values[-1]
    if not raw or len(raw) > max_digits or not raw.isascii() or not raw.isdecimal():
        if invalid == "reject":
            raise HTTPException(422, "invalid_input")
        return default
    value = int(raw)
    if invalid == "reject":
        if value < 1 or value > maximum:
            raise HTTPException(422, "invalid_input")
        return value
    return max(1, min(value, maximum))
