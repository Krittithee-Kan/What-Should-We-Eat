"""Rules for menu reports: logged-in users report a new dish or a new price.

A report changes nothing by itself. The menu only changes after
CONFIRMATIONS_NEEDED different people confirm the same report.
"""
from app.constants import CATEGORIES, CUISINES
from app.auth.voters import can_vote, require_voter
from app.presentation import CATEGORY_LABELS, CUISINE_LABELS

CONFIRMATIONS_NEEDED = 5
MAX_RESTAURANT_ID_LENGTH = 120
MAX_DISH_LENGTH = 120
MAX_VARIANT_LENGTH = 80
MAX_PRICE = 100000
KINDS = ("price_change", "new_dish")


class ReportError(ValueError):
    status = 400


class ReportLoginRequiredError(ReportError):
    status = 401


class ReportNotFoundError(ReportError):
    status = 404


class ReportConflictError(ReportError):
    status = 409


class TooManyReportsError(ReportError):
    status = 429


ERRORS_BY_CODE = {
    400: ReportError,
    401: ReportLoginRequiredError,
    404: ReportNotFoundError,
    409: ReportConflictError,
    429: TooManyReportsError,
}


def clean_restaurant_id(value):
    if not isinstance(value, str) or not value.strip():
        raise ReportError("A restaurant is required.")
    value = value.strip()
    if len(value) > MAX_RESTAURANT_ID_LENGTH:
        raise ReportError("That restaurant id is too long.")
    return value


def clean_report_id(value):
    if isinstance(value, bool) or not isinstance(value, int) or value < 1:
        raise ReportError("A report is required.")
    return value


def clean_price(value):
    """Prices are whole baht above 0, the same rule the database uses."""
    if isinstance(value, str) and value.strip().isdigit():
        value = int(value.strip())
    if isinstance(value, float) and value.is_integer():
        value = int(value)
    if isinstance(value, bool) or not isinstance(value, int) or not 1 <= value <= MAX_PRICE:
        raise ReportError("Enter the price in whole baht, more than 0.")
    return value


def clean_text(value, label, limit, required):
    if value is None:
        value = ""
    if not isinstance(value, str):
        raise ReportError(f"The {label} must be text.")
    value = " ".join(value.split())
    if required and not value:
        raise ReportError(f"Enter the {label}.")
    if len(value) > limit:
        raise ReportError(f"The {label} can be at most {limit} characters.")
    return value or None


def clean_submission(payload):
    """Check a report before it reaches the database and keep only the fields we need."""
    if not isinstance(payload, dict):
        raise ReportError("Request must be a JSON object")
    kind = payload.get("kind")
    if kind not in KINDS:
        raise ReportError("Choose what kind of change you are reporting.")
    report = {"kind": kind, "price": clean_price(payload.get("price"))}
    if kind == "price_change":
        menu_item_id = payload.get("menu_item_id")
        if not isinstance(menu_item_id, str) or not menu_item_id.strip() or len(menu_item_id) > 200:
            raise ReportError("Choose the dish whose price changed.")
        report["menu_item_id"] = menu_item_id.strip()
        return report
    report["dish"] = clean_text(payload.get("dish"), "dish name", MAX_DISH_LENGTH, True)
    report["variant"] = clean_text(payload.get("variant"), "size or option", MAX_VARIANT_LENGTH, False)
    if payload.get("cuisine") not in CUISINES:
        raise ReportError("Choose the food type.")
    if payload.get("category") not in CATEGORIES:
        raise ReportError("Choose the kind of dish.")
    report["cuisine"] = payload["cuisine"]
    report["category"] = payload["category"]
    return report


def whole(value):
    """Show 60 instead of 60.0 when the database sends a number."""
    if isinstance(value, float) and value.is_integer():
        return int(value)
    return value


def result_message(result, persistent=True):
    """A short sentence telling the user what happened to their report."""
    state = result.get("state")
    count = result.get("confirmations", 0)
    needed = result.get("needed", CONFIRMATIONS_NEEDED)
    if state == "removed":
        return "Your report was removed."
    if result.get("action") == "withdraw":
        return "Your confirmation was taken back."
    if state == "applied":
        if not persistent:
            return f"{needed} people agreed. In demo mode the menu itself does not change."
        return f"Thank you! {needed} people agreed, so the menu is updated. Open the restaurant again to see it."
    if state == "outdated":
        return "The menu changed in another way, so this report was closed. Thank you anyway."
    if result.get("already_confirmed"):
        return "You already confirmed this report."
    if result.get("joined"):
        return (f"Someone already reported the same thing, so yours counts as a confirmation. "
                f"{count} of {needed} people so far.")
    if result.get("action") == "confirm":
        return f"Thanks for confirming! {count} of {needed} people so far."
    return f"Report sent! It needs {needed - count} more {'person' if needed - count == 1 else 'people'} to confirm it."


def choices():
    return {
        "cuisines": [{"value": value, "label": CUISINE_LABELS.get(value, value.title())} for value in CUISINES],
        "categories": [{"value": value, "label": CATEGORY_LABELS.get(value, value.title())} for value in CATEGORIES],
    }


class ReportService:
    def __init__(self, repository, menu_for, needed=CONFIRMATIONS_NEEDED):
        """menu_for(restaurant_id) gives the dishes on the map, or None for an unknown restaurant."""
        self.repository = repository
        self.menu_for = menu_for
        self.needed = needed

    def _require(self, user):
        if not user:
            raise ReportLoginRequiredError("Please log in to report menu changes.")

    def list(self, restaurant_id, user):
        self._require(user)
        restaurant_id = clean_restaurant_id(restaurant_id)
        menu = self.menu_for(restaurant_id)
        if menu is None:
            raise ReportNotFoundError("That restaurant was not found.")
        reports = []
        for row in self.repository.list_for(restaurant_id):
            voters = row.get("voters") or []
            reports.append({
                "id": row["id"],
                "kind": row["kind"],
                "dish": row["dish"],
                "variant": row.get("variant"),
                "cuisine": CUISINE_LABELS.get(row.get("cuisine"), row.get("cuisine")),
                "category": CATEGORY_LABELS.get(row.get("dish_type"), row.get("dish_type")),
                "old_price": whole(row.get("old_price")),
                "new_price": whole(row["new_price"]),
                "confirmations": len(voters),
                "confirmed_by_me": user["id"] in voters,
                "created_at": row["created_at"],
            })
        reports.sort(key=lambda report: (-report["confirmations"], report["created_at"]))
        return {
            "logged_in": True,
            "can_vote": can_vote(user),
            "username": user["username"],
            "needed": self.needed,
            "changes_saved": self.repository.persistent,
            "reports": reports,
            "menu": menu,
            "choices": choices(),
        }

    def _act(self, action, restaurant_id, user, fields):
        self._require(user)
        if action in {"submit", "confirm"}:
            require_voter(user)
        restaurant_id = clean_restaurant_id(restaurant_id)
        result = self.repository.act(action, dict(fields, restaurant_id=restaurant_id,
                                                  user_id=user["id"], needed=self.needed))
        if not isinstance(result, dict):
            raise OSError("Report database returned an unexpected answer.")
        if "code" in result:
            error = ERRORS_BY_CODE.get(result["code"], ReportError)
            raise error(result.get("error") or "Something went wrong. Please try again.")
        result = dict(result, action=action)
        response = self.list(restaurant_id, user)
        response["result"] = {"state": result.get("state"), "report_id": result.get("report_id"),
                              "message": result_message(result, self.repository.persistent)}
        return response

    def submit(self, restaurant_id, user, payload):
        self._require(user)
        return self._act("submit", restaurant_id, user, clean_submission(payload))

    def confirm(self, restaurant_id, user, report_id):
        return self._act("confirm", restaurant_id, user, {"report_id": clean_report_id(report_id)})

    def withdraw(self, restaurant_id, user, report_id):
        return self._act("withdraw", restaurant_id, user, {"report_id": clean_report_id(report_id)})
