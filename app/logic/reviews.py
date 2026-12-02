"""Rules for restaurant reviews: who may write, what a review may contain, and summaries."""
MAX_COMMENT_LENGTH = 500
MAX_RESTAURANT_ID_LENGTH = 120


class ReviewError(ValueError):
    status = 400


class LoginRequiredError(ReviewError):
    status = 401


class RestaurantNotFoundError(ReviewError):
    status = 404


def clean_restaurant_id(value):
    if not isinstance(value, str) or not value.strip():
        raise ReviewError("A restaurant is required.")
    value = value.strip()
    if len(value) > MAX_RESTAURANT_ID_LENGTH:
        raise ReviewError("That restaurant id is too long.")
    return value


def clean_rating(value):
    if isinstance(value, bool) or not isinstance(value, int) or not 1 <= value <= 5:
        raise ReviewError("Choose 1 to 5 stars.")
    return value


def clean_comment(value):
    if value is None:
        return None
    if not isinstance(value, str):
        raise ReviewError("The comment must be text.")
    value = value.strip()
    if len(value) > MAX_COMMENT_LENGTH:
        raise ReviewError(f"The comment can be at most {MAX_COMMENT_LENGTH} characters.")
    return value or None


def summarize(reviews, viewer=None):
    viewer_id = viewer["id"] if viewer else None
    ordered = sorted(reviews, key=lambda review: review["updated_at"], reverse=True)
    shown = [
        {
            "username": review["username"],
            "rating": review["rating"],
            "comment": review["comment"],
            "created_at": review["created_at"],
            "updated_at": review["updated_at"],
            "mine": review["user_id"] == viewer_id,
        }
        for review in ordered
    ]
    count = len(shown)
    average = round(sum(review["rating"] for review in shown) / count, 1) if count else None
    mine = next((review for review in shown if review["mine"]), None)
    return {
        "count": count,
        "average": average,
        "reviews": shown,
        "my_review": mine,
        "logged_in": viewer is not None,
        "username": viewer["username"] if viewer else None,
    }


class ReviewService:
    def __init__(self, repository):
        self.repository = repository

    def list(self, restaurant_id, viewer=None):
        restaurant_id = clean_restaurant_id(restaurant_id)
        return summarize(self.repository.list_for(restaurant_id), viewer)

    def mine(self, user):
        if not user:
            raise LoginRequiredError("Please log in to see your reviews.")
        rows = sorted(self.repository.list_by_user(user["id"]),
                      key=lambda row: row["updated_at"], reverse=True)
        reviews = [
            {
                "restaurant_id": row["restaurant_id"],
                "restaurant_name": row.get("restaurant_name") or "Restaurant no longer listed",
                "branch_name": row.get("branch_name"),
                "available": bool(row.get("available")),
                "rating": row["rating"],
                "comment": row["comment"],
                "created_at": row["created_at"],
                "updated_at": row["updated_at"],
            }
            for row in rows
        ]
        return {"username": user["username"], "count": len(reviews), "reviews": reviews}

    def save(self, restaurant_id, user, rating, comment):
        if not user:
            raise LoginRequiredError("Please log in to leave a review.")
        restaurant_id = clean_restaurant_id(restaurant_id)
        saved = self.repository.upsert(restaurant_id, user["id"], clean_rating(rating), clean_comment(comment))
        if not saved:
            raise RestaurantNotFoundError("That restaurant was not found.")
        return self.list(restaurant_id, user)

    def delete(self, restaurant_id, user):
        if not user:
            raise LoginRequiredError("Please log in to manage your review.")
        restaurant_id = clean_restaurant_id(restaurant_id)
        self.repository.delete(restaurant_id, user["id"])
        return self.list(restaurant_id, user)
