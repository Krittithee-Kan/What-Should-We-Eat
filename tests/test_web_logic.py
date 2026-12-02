from app.logic.web import (
    bootstrap_response,
    filtered_selection_response,
    match_response,
    restaurant_from_form,
    restaurants_response,
    surprise_response,
)


RESTAURANTS = [
    {
        "id": "r1",
        "name": "Siam Kitchen",
        "menu": [
            {
                "dish": "Pad Thai",
                "cuisine": "thai",
                "category": "noodles",
                "price": 60,
            },
            {
                "dish": "Papaya Salad",
                "cuisine": "thai",
                "category": "salad",
                "price": 80,
            },
        ],
    },
    {
        "id": "r2",
        "name": "Ramen House",
        "menu": [
            {
                "dish": "Shoyu Ramen",
                "cuisine": "japanese",
                "category": "noodles",
                "price": 100,
            }
        ],
    },
]


def test_bootstrap_response_is_built_from_python_data():
    response = bootstrap_response(RESTAURANTS, "Saved data warning")

    assert response["dataset_count"] == "2 restaurants  ·  3 dishes"
    assert response["price_ceiling"] == 100
    assert response["price_ceiling_label"] == "฿100+"
    assert response["storage_message"] == "Saved data warning"
    assert response["cuisines"][0] == {"value": "thai", "label": "Thai"}


def test_match_response_applies_all_filters_in_python():
    response = match_response(
        RESTAURANTS,
        {
            "max_price": 60,
            "cuisines": ["thai"],
            "categories": ["noodles"],
        },
    )

    assert response == {
        "matches": [
            {
                "id": "r1",
                "name": "Siam Kitchen",
                "meta": "1 matching dishes  ·  ฿60",
            }
        ],
        "match_count": "1 of 2 restaurants",
        "dish_count": 1,
        "price_label": "Up to ฿60",
    }


def test_filtered_selection_uses_the_python_picker():
    response = filtered_selection_response(
        RESTAURANTS,
        {"categories": ["noodles"]},
        0,
    )

    assert response["candidate_count"] == 2
    assert response["selected"] == {
        "index": 0,
        "dish_name": "Pad Thai",
        "detail": "Siam Kitchen  ·  ฿60",
    }


def test_filtered_selection_returns_no_result_when_nothing_matches():
    response = filtered_selection_response(
        RESTAURANTS,
        {"categories": ["sushi"]},
        0,
    )

    assert response == {"candidate_count": 0, "selected": None}


def test_surprise_selection_is_fully_resolved_in_python():
    response = surprise_response(RESTAURANTS, 0.999, 0)

    assert response["candidate_count"] == 1
    assert response["selected"] == {
        "index": 0,
        "dish_name": "Shoyu Ramen",
        "detail": "Ramen House  ·  ฿100",
    }


def test_restaurant_form_values_are_normalized_before_validation():
    result = restaurant_from_form(
        {
            "name": "Siam Kitchen",
            "menu": [
                {
                    "dish": "  Pad Thai  ",
                    "cuisine": "thai",
                    "category": "noodles",
                    "price": "60",
                }
            ],
        }
    )

    assert result == {
        "name": "Siam Kitchen",
        "menu": [
            {
                "dish": "Pad Thai",
                "cuisine": "thai",
                "category": "noodles",
                "price": 60,
            }
        ],
    }


def test_restaurants_response_keeps_browser_data_minimal():
    assert restaurants_response(RESTAURANTS) == {
        "restaurants": [
            {"id": "r1", "name": "Siam Kitchen", "dish_count": 2},
            {"id": "r2", "name": "Ramen House", "dish_count": 1},
        ]
    }
