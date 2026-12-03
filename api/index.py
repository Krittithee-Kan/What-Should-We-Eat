"""Vercel Python Function; the existing adapter serves all API routes."""

from app.web import WebHandler


class handler(WebHandler):
    pass
