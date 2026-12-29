"""Read-only completion checks for local Antigravity and Codex indexes."""
from contextlib import closing
from datetime import datetime
import os
from pathlib import Path
import re
import sqlite3


RECENT_FINISH = 120
HOOK_GRACE = 5
ACTIVE = ("RUNNING", "BG_WAIT", "WAITING_FOR_INPUT")
TERMINAL = ("DONE", "ERROR", "CANCELED")


def _agy_indexes():
    for client in ("antigravity", "antigravity-cli"):
        db = Path.home() / ".gemini" / client / "conversation_summaries.db"
        if db.is_file():
            yield db


def _codex_index(prefix):
    home = Path(os.environ.get("CODEX_HOME") or Path.home() / ".codex")
    indexes = [p for p in home.glob(f"{prefix}_*.sqlite") if p.stem[len(prefix)+1:].isdigit()]
    return max(indexes, key=lambda p: int(p.stem[len(prefix)+1:]), default=None)


def _card_index(ids, codex):
    """Only read lifecycle metadata for the requested session IDs."""
    if not ids:
        return {}
    marks = ",".join("?" for _ in ids)
    try:
        if codex:
            db = _codex_index("state")
            if not db:
                return {}
            databases = [db]
            table, key = "threads", "id"
        else:
            databases = list(_agy_indexes())
            table, key = "conversation_summaries", "conversation_id"
    except OSError:
        return {}
    result = {}
    for db in databases:
        try:
            with closing(sqlite3.connect(db.as_uri() + "?mode=ro", uri=True, timeout=0.05)) as conn:
                columns = {r[1] for r in conn.execute(f"PRAGMA table_info({table})")}
                fields = (["rollout_path"] if codex else
                          ["status", "not_fully_idle", "killed", "last_modified_time"])
                select = ", ".join(f if f in columns else "NULL" for f in fields)
                rows = conn.execute(f"SELECT {key}, {select} FROM {table} WHERE {key} IN ({marks})", ids)
                for row in rows:
                    result.setdefault(row[0], dict(zip(fields, row[1:])))
        except (OSError, sqlite3.Error, ValueError):
            continue
    return result


def _codex_finishes(ids):
    """Only the latest turn of the indexed history segment can end a live card."""
    if not ids:
        return
    try:
        db = _codex_index("thread_history")
        if not db:
            return
        with closing(sqlite3.connect(db.as_uri() + "?mode=ro", uri=True, timeout=0.05)) as conn:
            for cid, info in _card_index(ids, True).items():
                path = info.get("rollout_path")
                if not isinstance(path, str):
                    continue
                match = re.search(r"-" + re.escape(cid) + r"(?:_([0-9a-f-]{36}))?\.jsonl$", path)
                if not match:
                    continue
                row = conn.execute(
                    "SELECT status, completed_at, turn_id FROM thread_turns WHERE thread_id=? "
                    "ORDER BY rollout_ordinal DESC LIMIT 1", (match[1] or cid,)).fetchone()
                if row and isinstance(row[1], (int, float)) and row[1] > 0:
                    status = {"completed": "DONE", "failed": "ERROR", "interrupted": "CANCELED"}.get(row[0])
                    if status:
                        yield "codex:" + cid, status, row[1], row[2]
    except (OSError, sqlite3.Error, ValueError):
        return


def _agy_finishes(ids):
    for cid, info in _card_index(ids, False).items():
        # IDLE by itself also describes a turn waiting on background work.
        if info["status"] != "CASCADE_RUN_STATUS_IDLE" or info["not_fully_idle"] != 0:
            continue
        try:
            stamp = info["last_modified_time"]
            if not isinstance(stamp, str):
                continue
            end = datetime.fromisoformat(stamp.replace("Z", "+00:00")).timestamp()
        except (TypeError, ValueError, OSError, OverflowError):
            continue
        yield cid, "CANCELED" if info["killed"] else "DONE", end, None


def confirmed_finishes(sessions, now, repair_shutdowns=False):
    """Return corrections backed by local client records. Never finish by age alone."""
    codex, agy = [], []
    for cid, item in sessions.items():
        active = item.get("status") in ACTIVE
        shutdown = repair_shutdowns and item.get("lastEvent") == "SessionEnd" and item.get("status") == "DONE"
        if not (active or shutdown) or now - item.get("updatedAt", now) < HOOK_GRACE:
            continue  # Let normal Stop hooks finish recording the turn first.
        if cid.startswith("codex:"):
            codex.append(cid[6:])
        elif active:
            agy.append(cid)
    result = {}
    for cid, status, end, turn in (*_codex_finishes(codex), *_agy_finishes(agy)):
        item = sessions[cid]
        if end > now - HOOK_GRACE:
            continue
        if cid.startswith("codex:") and item.get("turnId") and turn != item["turnId"]:
            continue
        if item.get("status") == "DONE":
            # A legacy SessionEnd stamped the shutdown time over a prior Stop.
            if end >= item.get("updatedAt", now) or end < int(item.get("turnStartTs", 0)):
                continue
        elif end < item.get("updatedAt", now):
            continue  # A previous turn ended before this hook.
        corrected = dict(item, status=status, updatedAt=end, statusSince=end,
                         fullyIdle=True, lastEvent="IndexConfirmed")
        if item.get("status") != "DONE" and status != "CANCELED" and now - end <= RECENT_FINISH:
            corrected["unread"] = True
        result[cid] = corrected
    return result
