import json

import pytest

from app.data.memory_reviews import MemoryReviewRepository
from app.data.postgres_reviews import PostgresReviewRepository, build_script
from app.logic.reviews import (
    LoginRequiredError,
    RestaurantNotFoundError,
    ReviewError,
    ReviewService,
    clean_comment,
    clean_rating,
    summarize,
)

KRIT = {"id": 1, "username": "krit"}
NAPAT = {"id": 2, "username": "napat"}


def make_service(known=("r1", "r2")):
    repository = MemoryReviewRepository(restaurant_exists=lambda rid: rid in known,
                                        usernames={1: "krit", 2: "napat"})
    return ReviewService(repository)


@pytest.mark.parametrize("rating", [1, 3, 5])
def test_ratings_from_one_to_five_are_accepted(rating):
    assert clean_rating(rating) == rating


@pytest.mark.parametrize("rating", [0, 6, -1, 4.5, "5", None, True])
def test_other_ratings_are_rejected(rating):
    with pytest.raises(ReviewError):
        clean_rating(rating)


def test_comment_is_optional_and_trimmed():
    assert clean_comment(None) is None
    assert clean_comment("   ") is None
    assert clean_comment("  Tasty  ") == "Tasty"


def test_comment_length_limit_is_inclusive():
    assert clean_comment("a" * 500) == "a" * 500
    with pytest.raises(ReviewError):
        clean_comment("a" * 501)


def test_guest_cannot_write_or_delete_but_can_read():
    service = make_service()
    with pytest.raises(LoginRequiredError):
        service.save("r1", None, 5, "Nice")
    with pytest.raises(LoginRequiredError):
        service.delete("r1", None)
    assert service.list("r1", None)["logged_in"] is False


def test_one_review_per_user_is_updated_not_duplicated():
    service = make_service()
    service.save("r1", KRIT, 5, "Great")
    result = service.save("r1", KRIT, 2, "Changed my mind")
    assert result["count"] == 1
    assert result["my_review"]["rating"] == 2
    assert result["my_review"]["comment"] == "Changed my mind"


def test_average_and_count_across_users():
    service = make_service()
    service.save("r1", KRIT, 5, None)
    result = service.save("r1", NAPAT, 2, "Too salty")
    assert result["count"] == 2
    assert result["average"] == 3.5


def test_reviews_belong_to_one_restaurant():
    service = make_service()
    service.save("r1", KRIT, 5, None)
    assert service.list("r2", KRIT)["count"] == 0


def test_mine_marks_only_the_viewers_review():
    service = make_service()
    service.save("r1", KRIT, 5, None)
    service.save("r1", NAPAT, 4, None)
    mine = [review["username"] for review in service.list("r1", NAPAT)["reviews"] if review["mine"]]
    assert mine == ["napat"]
    assert not any(review["mine"] for review in service.list("r1", None)["reviews"])


def test_deleting_removes_only_your_own_review():
    service = make_service()
    service.save("r1", KRIT, 5, None)
    service.save("r1", NAPAT, 3, None)
    result = service.delete("r1", KRIT)
    assert [review["username"] for review in result["reviews"]] == ["napat"]


def test_unknown_restaurant_is_rejected():
    with pytest.raises(RestaurantNotFoundError):
        make_service().save("missing", KRIT, 5, None)


def test_empty_summary_has_no_average():
    assert summarize([], None) == {"count": 0, "average": None, "reviews": [], "my_review": None,
                                   "logged_in": False, "username": None}


def test_newest_review_is_listed_first():
    reviews = [
        {"user_id": 1, "username": "krit", "rating": 5, "comment": None, "created_at": "a", "updated_at": "2026-12-01"},
        {"user_id": 2, "username": "napat", "rating": 3, "comment": None, "created_at": "a", "updated_at": "2026-12-02"},
    ]
    assert [review["username"] for review in summarize(reviews)["reviews"]] == ["napat", "krit"]


def test_comment_reaches_sql_only_as_hex():
    comment = "'; DROP TABLE restaurant_reviews; -- \\ ร้านอร่อย"
    script = build_script("SELECT 1;", {"comment": comment})
    first_line = script.splitlines()[0]
    assert "DROP" not in script and "ร้าน" not in script
    encoded = first_line.split("'")[1]
    assert json.loads(bytes.fromhex(encoded).decode("utf-8"))["comment"] == comment


class FakeDatabase:
    def __init__(self, answer):
        self.answer = answer
        self.scripts = []

    def __call__(self, script):
        self.scripts.append(script)
        return self.answer


def test_postgres_upsert_reports_unknown_restaurant_as_not_saved():
    assert PostgresReviewRepository(FakeDatabase('{"saved": false}')).upsert("x", 1, 5, None) is False
    assert PostgresReviewRepository(FakeDatabase('{"saved": true}')).upsert("x", 1, 5, None) is True


def test_postgres_unexpected_output_is_a_service_error():
    with pytest.raises(OSError):
        PostgresReviewRepository(FakeDatabase("oops")).list_for("r1")


def make_named_service():
    names = {"r1": "Baan Khun Mon Noodles", "r2": "Aroi Rim Rang"}
    listed = {"r1", "r2"}
    repository = MemoryReviewRepository(restaurant_exists=lambda rid: rid in listed,
                                        usernames={1: "krit", 2: "napat"},
                                        restaurant_name=lambda rid: names.get(rid) if rid in listed else None)
    return ReviewService(repository), listed


def test_my_reviews_need_a_login():
    service, _ = make_named_service()
    with pytest.raises(LoginRequiredError):
        service.mine(None)


def test_my_reviews_list_every_restaurant_i_reviewed_newest_first():
    service, _ = make_named_service()
    service.save("r1", KRIT, 5, "Great")
    service.save("r2", KRIT, 3, None)
    service.save("r1", NAPAT, 1, "Not for me")
    mine = service.mine(KRIT)
    assert mine["count"] == 2
    assert [review["restaurant_name"] for review in mine["reviews"]] == ["Aroi Rim Rang", "Baan Khun Mon Noodles"]
    assert [review["rating"] for review in mine["reviews"]] == [3, 5]
    assert all(review["available"] for review in mine["reviews"])


def test_editing_from_my_reviews_updates_the_same_review():
    service, _ = make_named_service()
    service.save("r1", KRIT, 5, "Great")
    service.save("r1", KRIT, 2, "Changed")
    mine = service.mine(KRIT)
    assert mine["count"] == 1
    assert (mine["reviews"][0]["rating"], mine["reviews"][0]["comment"]) == (2, "Changed")


def test_review_of_a_removed_restaurant_is_shown_but_marked_unavailable():
    service, listed = make_named_service()
    service.save("r1", KRIT, 4, None)
    listed.discard("r1")
    review = service.mine(KRIT)["reviews"][0]
    assert review["available"] is False
    assert review["restaurant_name"] == "Restaurant no longer listed"


def test_postgres_my_reviews_uses_only_the_user_id():
    database = FakeDatabase("[]")
    assert PostgresReviewRepository(database).list_by_user(7) == []
    encoded = database.scripts[0].splitlines()[0].split("'")[1]
    assert json.loads(bytes.fromhex(encoded).decode("utf-8")) == {"user_id": 7}
