"""Menu reports kept only in memory, used in demo mode and in tests.

It follows the same rules as public.menu_report_action in the database.
apply(report) is called when enough people agree; in demo mode it does nothing.
"""
import threading
from datetime import datetime, timezone

MAX_OPEN_REPORTS = 20


def _same(a, b):
    return (a or "").strip().lower() == (b or "").strip().lower()


class MemoryReportRepository:
    persistent = False

    def __init__(self, menu_for, apply=lambda report: True):
        """menu_for(restaurant_id) gives the dishes on the menu, or None for an unknown restaurant."""
        self._menu_for = menu_for
        self._apply = apply
        self._reports = {}
        self._next_id = 1
        self._lock = threading.Lock()

    def list_for(self, restaurant_id):
        with self._lock:
            return [dict(report, voters=list(report["voters"])) for report in self._reports.values()
                    if report["restaurant_id"] == restaurant_id and report["status"] == "pending"]

    def act(self, action, payload):
        with self._lock:
            if action == "submit":
                return self._submit(payload)
            report = self._reports.get(payload.get("report_id"))
            if report is None:
                return {"code": 404, "error": "That report no longer exists. Refresh the page."}
            if action == "confirm":
                return self._vote(report, payload["user_id"], payload["needed"], False)
            if action == "withdraw":
                if report["status"] != "pending":
                    return {"code": 409, "error": "This report is already closed."}
                if payload["user_id"] in report["voters"]:
                    report["voters"].remove(payload["user_id"])
                left = len(report["voters"])
                if not left:
                    del self._reports[report["id"]]
                return {"report_id": report["id"], "state": "pending" if left else "removed",
                        "confirmations": left, "needed": payload["needed"]}
            return {"code": 400, "error": "Unknown report action."}

    def _submit(self, payload):
        menu = self._menu_for(payload["restaurant_id"])
        if menu is None:
            return {"code": 404, "error": "That restaurant was not found."}
        price = payload["price"]
        pending = [r for r in self._reports.values()
                   if r["restaurant_id"] == payload["restaurant_id"] and r["status"] == "pending"
                   and r["kind"] == payload["kind"] and r["new_price"] == price]
        if payload["kind"] == "price_change":
            item = next((m for m in menu if m["id"] == payload["menu_item_id"]), None)
            if item is None:
                return {"code": 404, "error": "That dish is no longer on the menu. Refresh the page."}
            if item.get("price_thb") == price:
                return {"code": 409, "error": "The menu already shows this price."}
            existing = next((r for r in pending if r["menu_item_id"] == item["id"]), None)
            fields = {"menu_item_id": item["id"], "dish": item["name"], "variant": item.get("variant"),
                      "dish_type": None, "cuisine": None, "old_price": item.get("price_thb")}
        else:
            if any(_same(m["name"], payload["dish"]) and _same(m.get("variant"), payload.get("variant"))
                   for m in menu):
                return {"code": 409, "error": "This dish is already on the menu. Report a price change instead."}
            existing = next((r for r in pending if _same(r["dish"], payload["dish"])
                             and _same(r["variant"], payload.get("variant"))), None)
            fields = {"menu_item_id": None, "dish": payload["dish"], "variant": payload.get("variant"),
                      "dish_type": payload["category"], "cuisine": payload["cuisine"], "old_price": None}
        if existing:
            return self._vote(existing, payload["user_id"], payload["needed"], True)
        mine = sum(1 for r in self._reports.values()
                   if r["created_by"] == payload["user_id"] and r["status"] == "pending")
        if mine >= MAX_OPEN_REPORTS:
            return {"code": 429, "error": "You have 20 reports waiting. Wait until some are confirmed."}
        report = dict(fields, id=self._next_id, restaurant_id=payload["restaurant_id"], kind=payload["kind"],
                      new_price=price, status="pending", created_by=payload["user_id"], voters=[],
                      created_at=datetime.now(timezone.utc).isoformat())
        self._reports[report["id"]] = report
        self._next_id += 1
        return self._vote(report, payload["user_id"], payload["needed"], False)

    def _vote(self, report, user_id, needed, joined):
        already = user_id in report["voters"]
        if report["status"] == "pending" and not already:
            report["voters"].append(user_id)
        if report["status"] == "pending" and len(report["voters"]) >= needed:
            report["status"] = "applied" if self._apply(dict(report)) else "outdated"
        return {"report_id": report["id"], "state": report["status"], "confirmations": len(report["voters"]),
                "needed": needed, "joined": joined, "already_confirmed": already}
