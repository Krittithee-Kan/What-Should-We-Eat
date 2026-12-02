"""Validate optional price bounds before filtering or selecting dishes."""

from decimal import Decimal, InvalidOperation
import re


class PriceRangeError(ValueError):
    pass


def parse_price(value):
    if value is None or value == "":
        return None
    text = str(value).strip()
    if not re.fullmatch(r"[0-9]+(?:\.[0-9]*)?|\.[0-9]+", text):
        raise PriceRangeError("Prices must be non-negative numbers.")
    try:
        return Decimal(text)
    except InvalidOperation as error:
        raise PriceRangeError("Prices must be non-negative numbers.") from error


def parse_price_range(payload):
    minimum = parse_price(payload.get("min_price"))
    maximum = parse_price(payload.get("max_price"))
    if minimum is not None and maximum is not None and maximum <= minimum:
        raise PriceRangeError("Maximum price must be greater than minimum price.")
    return minimum, maximum
