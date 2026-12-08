"""Catalog voting is an owner-granted capability, separate from public signup."""
import os


class VotingPermissionError(PermissionError):
    status = 403


def can_vote(user):
    if not isinstance(user, dict) or type(user.get("id")) is not int or user["id"] <= 0:
        return False
    # IDs cannot be claimed by registering an owner's name. Empty config denies.
    allowed = {value.strip() for value in os.environ.get("TRUSTED_VOTER_IDS", "").split(",")}
    return str(user["id"]) in allowed


def require_voter(user):
    if not can_vote(user):
        raise VotingPermissionError("Only owner-approved accounts can propose or confirm catalog changes.")
