import pytest

from app.logic.price_range import PriceRangeError, parse_price_range
from app.logic.web import match_response, filtered_selection_response


RESTAURANTS = [{"id": "r1", "name": "Kitchen", "menu": [
    {"dish": "Rice", "price": 50, "cuisine": "thai", "category": "rice"},
    {"dish": "Noodles", "price": 60, "cuisine": "thai", "category": "noodles"},
    {"dish": "Ramen", "price": 100, "cuisine": "japanese", "category": "noodles"},
]}]


@pytest.mark.parametrize("payload,count", [
    ({}, 3),
    ({"min_price": "", "max_price": ""}, 3),
    ({"min_price": "60"}, 2),
    ({"max_price": "60"}, 2),
    ({"min_price": "50", "max_price": "60"}, 2),
    ({"min_price": "50.5", "max_price": "60.5"}, 1),
    ({"max_price": "0"}, 0),
    ({"min_price": "101"}, 0),
])
def test_inclusive_optional_dish_price_bounds(payload, count):
    result = match_response(RESTAURANTS, payload)
    assert result["dish_count"] == count
    assert len(result["matches"]) == int(count > 0)


@pytest.mark.parametrize("value", [-1, "-1", "abc", True, [], {}, "NaN", "Infinity", "1e2"])
@pytest.mark.parametrize("field", ["min_price", "max_price"])
def test_invalid_price_values_are_rejected(field, value):
    with pytest.raises(PriceRangeError, match="non-negative"):
        parse_price_range({field: value})


@pytest.mark.parametrize("maximum", ["59", "60"])
def test_maximum_must_be_strictly_greater_for_matches_and_spin(maximum):
    payload = {"min_price": "60", "max_price": maximum}
    for operation in [lambda: match_response(RESTAURANTS, payload),
                      lambda: filtered_selection_response(RESTAURANTS, payload, 0)]:
        with pytest.raises(PriceRangeError) as error:
            operation()
        assert str(error.value) == "Maximum price must be greater than minimum price."


@pytest.mark.parametrize("random_number", [0, 0.5, 0.999])
def test_selection_combines_range_with_cuisine_and_category(random_number):
    payload = {"min_price": "50", "max_price": "100",
               "cuisines": ["thai"], "categories": ["noodles"]}
    result = filtered_selection_response(RESTAURANTS, payload, random_number)
    assert result["candidate_count"] == 1
    assert result["selected"]["dish_name"] == "Noodles"
