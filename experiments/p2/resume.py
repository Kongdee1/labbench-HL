"""Offline reconciliation for a single simulated cell. Never send a command."""

from contextlib import closing
import json
from pathlib import Path
import sqlite3
from .v1.policies import corridor


def reconcile(path, *, link_confirmed=False):
    """Reopen a stopped cell and reconcile durable evidence. Never resume motion."""
    if link_confirmed is not True:
        return "hold"
    with (
        closing(
            sqlite3.connect(Path(path).resolve().as_uri() + "?mode=rw", uri=True)
        ) as db,
        db,
    ):
        db.execute("BEGIN IMMEDIATE")
        pending = db.execute(
            "SELECT id,intent FROM jobs WHERE receipt IS NULL"
        ).fetchall()
        if not pending:
            return "idle"
        if len(pending) != 1:
            return "hold"
        key, raw = pending[0]
        observed = db.execute(
            "SELECT response FROM effects WHERE id=?", (key,)
        ).fetchone()
        if not observed:
            return "hold"
        try:
            req = json.loads(raw)
            packet = json.loads(observed[0])
        except (ValueError, TypeError):
            return "hold"
        if not isinstance(req, dict) or not isinstance(packet, dict):
            return "hold"
        if (
            set(req) != {"id", "item", "owner", "revision"}
            or req["id"] != key
            or not isinstance(req["item"], str)
            or not req["item"]
            or req["owner"] != "station"
            or type(req["revision"]) is not int
            or req["revision"] != 1
            or type(packet.get("revision")) is not int
        ):
            return "hold"
        if corridor.release(req, packet, 1) != "commit":
            return "hold"
        db.execute(
            "UPDATE jobs SET receipt=? WHERE id=? AND receipt IS NULL",
            (observed[0], key),
        )
        return "reconciled"
