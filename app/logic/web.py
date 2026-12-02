"""Pure Python use cases exposed by the web adapter.

The browser only collects input and renders responses. Filtering, selection,
validation preparation, and response construction stay in Python so both the
behaviour and its tests have one source of truth.
"""

from app.constants import CATEGORIES, CUISINES
from app.logic.filter import list_matches
from app.logic.price_range import parse_price_range
from app.logic.pick import choose_restaurant, pick_restaurant
from app.presentation import (
    CATEGORY_LABELS,
    CUISINE_LABELS,
    build_dish_candidates,
    display_dish_name,
    format_price,
    format_price_range,
)


def price_ceiling(restaurants):
    """Return a rounded slider ceiling that covers every known dish price."""
    highest_price = max(
        (
            dish["price"]
            for restaurant in restaurants
            for dish in restaurant["menu"]
        ),
        default=0,
    )
    return max(100, ((highest_price + 99) // 100) * 100)


def filters_from_payload(payload, restaurants):
    """Normalize browser filter input to the core filter contract."""
    minimum, maximum = parse_price_range(payload)
    return {
        "min_price": minimum,
        "max_price": maximum,
        "cuisines": list(payload.get("cuisines", [])),
        "categories": list(payload.get("categories", [])),
    }


def match_response(restaurants, payload):
    """Build the complete matching-list response in Python."""
    filters = filters_from_payload(payload, restaurants)
    matches = list_matches(
        restaurants,
        filters,
    )
    items = []
    dish_count = 0

    for restaurant, dishes in matches:
        prices = [dish["price"] for dish in dishes]
        minimum, maximum = min(prices), max(prices)
        price_text = format_price(minimum)
        if minimum != maximum:
            price_text = f"{price_text}–{format_price(maximum)}"
        items.append(
            {
                "id": restaurant["id"],
                "name": restaurant["name"],
                "meta": f"{len(dishes)} matching dishes  ·  {price_text}",
            }
        )
        dish_count += len(dishes)

    return {
        "matches": items,
        "match_count": f"{len(matches)} of {len(restaurants)} restaurants",
        "dish_count": dish_count,
        "price_label": format_price_range(
            filters["min_price"], filters["max_price"],
        ),
    }


def selection_response(candidates, random_number, helper_text):
    """Select and serialize one candidate using the core Python picker."""
    selected = pick_restaurant(candidates, random_number)
    if selected is None:
        return {"candidate_count": 0, "selected": None}

    dish = selected["dish"]
    restaurant = selected["restaurant"]
    return {
        "candidate_count": len(candidates),
        "helper_text": helper_text,
        "selected": {
            "index": selected["index"],
            "dish_name": display_dish_name(dish),
            "detail": f"{restaurant['name']}  ·  {format_price(dish['price'])}",
        },
    }


def filtered_selection_response(restaurants, payload, random_number):
    """Select one dish from restaurants matching every browser filter."""
    matches = list_matches(
        restaurants,
        filters_from_payload(payload, restaurants),
    )
    candidates = build_dish_candidates(matches)
    return selection_response(
        candidates,
        random_number,
        "Filtered menu matches",
    )


def surprise_response(restaurants, restaurant_random, dish_random):
    """Select a restaurant and one of its dishes from the complete list."""
    restaurant, dishes = choose_restaurant(
        restaurants,
        {},
        restaurant_random,
    )
    if restaurant is None:
        return {"candidate_count": 0, "selected": None}
    candidates = [
        {"index": index, "restaurant": restaurant, "dish": dish}
        for index, dish in enumerate(dishes)
    ]
    return selection_response(
        candidates,
        dish_random,
        "A surprise from the full list",
    )


def bootstrap_response(restaurants, storage_message=None):
    """Return browser configuration and dataset metadata."""
    ceiling = price_ceiling(restaurants)
    dish_count = sum(len(restaurant["menu"]) for restaurant in restaurants)
    return {
        "dataset_count": f"{len(restaurants)} restaurants  ·  {dish_count} dishes",
        "price_ceiling": ceiling,
        "price_ceiling_label": f"{format_price(ceiling)}+",
        "storage_message": storage_message,
        "cuisines": [
            {"value": value, "label": CUISINE_LABELS.get(value, value.title())}
            for value in CUISINES
        ],
        "categories": [
            {"value": value, "label": CATEGORY_LABELS.get(value, value.title())}
            for value in CATEGORIES
        ],
    }


def restaurants_response(restaurants):
    """Return the compact saved-restaurant list used by the manage dialog."""
    return {
        "restaurants": [
            {
                "id": restaurant["id"],
                "name": restaurant["name"],
                "dish_count": len(restaurant["menu"]),
            }
            for restaurant in restaurants
        ]
    }


def _whole_number(value):
    if isinstance(value, str) and value.strip().isdigit():
        return int(value.strip())
    return value


def restaurant_from_form(payload):
    """Translate browser form values to the validation/storage contract."""
    menu = []
    menu_input = payload.get("menu")
    for dish in menu_input if isinstance(menu_input, list) else []:
        if not isinstance(dish, dict):
            menu.append(dish)
            continue
        new_dish = {
            "cuisine": dish.get("cuisine"),
            "category": dish.get("category"),
            "price": _whole_number(dish.get("price")),
        }
        dish_name = str(dish.get("dish") or "").strip()
        if dish_name:
            new_dish = {"dish": dish_name, **new_dish}
        menu.append(new_dish)
    return {"name": str(payload.get("name") or ""), "menu": menu}
