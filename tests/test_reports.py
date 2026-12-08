import json

import pytest

from app.data.memory_reports import MemoryReportRepository
from app.data.postgres_reports import ACTION_SQL, PostgresReportRepository
from app.logic.reports import (
    CONFIRMATIONS_NEEDED,
    ReportConflictError,
    ReportError,
    ReportLoginRequiredError,
    ReportNotFoundError,
    ReportService,
    TooManyReportsError,
    clean_price,
    clean_submission,
    result_message,
)

MENU = {"r1": [{"id": "m1", "name": "Rice with Omelet", "variant": None, "price_thb": 55}], "r2": []}
USERS = [{"id": n, "username": f"user{n}"} for n in range(1, 8)]


@pytest.fixture(autouse=True)
def approved_test_voters(monkeypatch):
    monkeypatch.setenv("TRUSTED_VOTER_IDS", ",".join(str(user["id"]) for user in USERS))


def make_service():
    applied = []

    def apply(report):
        applied.append(report)
        return True

    menu_for = MENU.get
    service = ReportService(MemoryReportRepository(menu_for=menu_for, apply=apply), menu_for=menu_for)
    return service, applied


PRICE = {"kind": "price_change", "menu_item_id": "m1", "price": 60}
NEW_DISH = {"kind": "new_dish", "dish": "Pad Thai", "variant": "", "cuisine": "thai",
            "category": "noodles", "price": 50}


def test_the_change_needs_five_people():
    assert CONFIRMATIONS_NEEDED == 5


@pytest.mark.parametrize("value, expected", [(60, 60), ("60", 60), (60.0, 60), (" 75 ", 75), (100000, 100000)])
def test_prices_are_whole_baht(value, expected):
    assert clean_price(value) == expected


@pytest.mark.parametrize("value", [0, -5, 60.5, "60.5", "abc", "", None, True, 100001, float("nan")])
def test_bad_prices_are_refused(value):
    with pytest.raises(ReportError):
        clean_price(value)


def test_a_new_dish_needs_a_name_a_food_type_and_a_kind_of_dish():
    assert clean_submission(NEW_DISH)["dish"] == "Pad Thai"
    assert clean_submission(NEW_DISH)["variant"] is None
    for missing in ("dish", "cuisine", "category"):
        with pytest.raises(ReportError):
            clean_submission(dict(NEW_DISH, **{missing: ""}))
    with pytest.raises(ReportError):
        clean_submission(dict(NEW_DISH, cuisine="martian"))


def test_extra_spaces_in_a_dish_name_are_removed():
    assert clean_submission(dict(NEW_DISH, dish="  Pad   Thai "))["dish"] == "Pad Thai"


def test_guests_cannot_see_or_send_reports():
    service, _ = make_service()
    with pytest.raises(ReportLoginRequiredError):
        service.list("r1", None)
    with pytest.raises(ReportLoginRequiredError):
        service.submit("r1", None, PRICE)
    with pytest.raises(ReportLoginRequiredError):
        service.confirm("r1", None, 1)


def test_unknown_restaurant_is_not_found():
    service, _ = make_service()
    with pytest.raises(ReportNotFoundError):
        service.list("nope", USERS[0])


def test_a_report_does_not_change_the_menu_right_away():
    service, applied = make_service()
    response = service.submit("r1", USERS[0], PRICE)
    assert response["result"]["state"] == "pending"
    assert "4 more people" in response["result"]["message"]
    report = response["reports"][0]
    assert (report["old_price"], report["new_price"], report["confirmations"]) == (55, 60, 1)
    assert report["confirmed_by_me"] is True
    assert applied == []


def test_the_same_report_from_another_person_counts_as_a_confirmation():
    service, _ = make_service()
    service.submit("r1", USERS[0], PRICE)
    response = service.submit("r1", USERS[1], PRICE)
    assert len(response["reports"]) == 1
    assert response["reports"][0]["confirmations"] == 2
    assert "counts as a confirmation" in response["result"]["message"]


def test_one_person_cannot_confirm_twice():
    service, applied = make_service()
    report_id = service.submit("r1", USERS[0], PRICE)["reports"][0]["id"]
    for _ in range(5):
        response = service.confirm("r1", USERS[0], report_id)
    assert response["reports"][0]["confirmations"] == 1
    assert response["result"]["message"] == "You already confirmed this report."
    assert applied == []


def test_the_menu_changes_on_the_fifth_different_person():
    service, applied = make_service()
    report_id = service.submit("r1", USERS[0], PRICE)["reports"][0]["id"]
    for user in USERS[1:4]:
        assert service.confirm("r1", user, report_id)["result"]["state"] == "pending"
    assert applied == []
    response = service.confirm("r1", USERS[4], report_id)
    assert response["result"]["state"] == "applied"
    assert response["reports"] == []
    assert len(applied) == 1 and applied[0]["new_price"] == 60


def test_a_different_price_is_a_different_report():
    service, _ = make_service()
    service.submit("r1", USERS[0], PRICE)
    response = service.submit("r1", USERS[1], dict(PRICE, price=65))
    assert sorted(r["new_price"] for r in response["reports"]) == [60, 65]


def test_reporting_the_price_already_on_the_menu_is_refused():
    service, _ = make_service()
    with pytest.raises(ReportConflictError):
        service.submit("r1", USERS[0], dict(PRICE, price=55))


def test_a_dish_already_on_the_menu_cannot_be_reported_as_new():
    service, _ = make_service()
    with pytest.raises(ReportConflictError):
        service.submit("r1", USERS[0], dict(NEW_DISH, dish="rice with omelet"))


def test_new_dish_reports_match_without_caring_about_capital_letters():
    service, _ = make_service()
    service.submit("r2", USERS[0], NEW_DISH)
    response = service.submit("r2", USERS[1], dict(NEW_DISH, dish="pad thai"))
    assert response["reports"][0]["confirmations"] == 2
    assert response["reports"][0]["cuisine"] == "Thai"
    assert response["reports"][0]["category"] == "Noodles"


def test_taking_back_the_last_confirmation_removes_the_report():
    service, _ = make_service()
    report_id = service.submit("r1", USERS[0], PRICE)["reports"][0]["id"]
    service.confirm("r1", USERS[1], report_id)
    response = service.withdraw("r1", USERS[1], report_id)
    assert response["reports"][0]["confirmations"] == 1
    assert response["result"]["message"] == "Your confirmation was taken back."
    response = service.withdraw("r1", USERS[0], report_id)
    assert response["reports"] == []
    assert response["result"]["message"] == "Your report was removed."
    with pytest.raises(ReportNotFoundError):
        service.confirm("r1", USERS[2], report_id)


def test_one_person_can_have_at_most_twenty_open_reports():
    service, _ = make_service()
    for price in range(100, 120):
        service.submit("r1", USERS[0], dict(PRICE, price=price))
    with pytest.raises(TooManyReportsError):
        service.submit("r1", USERS[0], dict(PRICE, price=200))


def test_demo_mode_says_the_menu_is_not_saved():
    assert "demo mode" in result_message({"state": "applied", "needed": 5}, persistent=False)


class FakeDatabase:
    def __init__(self, answer):
        self.answer = answer
        self.scripts = []

    def __call__(self, script):
        self.scripts.append(script)
        return self.answer


def test_postgres_values_only_reach_sql_as_hex():
    database = FakeDatabase(json.dumps({"state": "pending"}))
    PostgresReportRepository(database).act("submit", {"dish": "x'); DROP TABLE menu_items; --"})
    script = database.scripts[0]
    assert "DROP TABLE" not in script
    assert ACTION_SQL in script


def test_postgres_errors_become_the_right_message():
    database = FakeDatabase(json.dumps({"code": 409, "error": "The menu already shows this price."}))
    service = ReportService(PostgresReportRepository(database), menu_for=MENU.get)
    with pytest.raises(ReportConflictError, match="already shows"):
        service.submit("r1", USERS[0], PRICE)


def test_unexpected_database_output_becomes_a_service_error():
    with pytest.raises(OSError):
        PostgresReportRepository(FakeDatabase("not json")).list_for("r1")
