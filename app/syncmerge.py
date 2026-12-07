"""Shared merge for notes.json version 3 (copy of merge_ref.py from the sync protocol; keep the two identical).

Pure Python 3.9+, no dependencies. The Windows app may import or copy it;
the Android app's Kotlin merge must give identical results on vectors/*.json.
"""
from __future__ import annotations

import copy
import json
from datetime import datetime, timezone, timedelta

PER_DAY = ("ticks", "done_dates", "skipped", "rstate", "day_updated")
CONFLICT_KEYS = ("text", "items", "greg", "rule")
PURGE_MS = 180 * 24 * 3600 * 1000
_EPOCH = datetime(1970, 1, 1, tzinfo=timezone.utc)


def instant(s) -> int:
    """Epoch ms of a stamp. Zone-less stamps are local time. Bad/empty -> 0."""
    if not isinstance(s, str) or not s:
        return 0
    t = s.strip()
    try:
        if t.endswith("Z") or t.endswith("z"):
            t = t[:-1] + "+00:00"
        # fromisoformat before 3.11 accepts at most 6 fraction digits; trim longer ones
        if "." in t:
            head, frac = t.split(".", 1)
            digits = ""
            rest = ""
            for i, ch in enumerate(frac):
                if ch.isdigit():
                    digits += ch
                else:
                    rest = frac[i:]
                    break
            t = head + "." + (digits[:6].ljust(3, "0")) + rest
        d = datetime.fromisoformat(t)
        if d.tzinfo is None:
            d = d.astimezone()  # local time of this device
        return (d - _EPOCH) // timedelta(milliseconds=1)
    except Exception:
        return 0


def stamp_now(now_ms: int | None = None) -> str:
    d = datetime.now(timezone.utc) if now_ms is None else datetime.fromtimestamp(now_ms / 1000, timezone.utc)
    return d.strftime("%Y-%m-%dT%H:%M:%S.") + f"{d.microsecond // 1000:03d}Z"


def _canon(v) -> str:
    return json.dumps(v, sort_keys=True, ensure_ascii=False, separators=(",", ":"))


def _days(n: dict) -> set:
    out = set()
    for k in ("ticks", "rstate", "day_updated"):
        v = n.get(k)
        if isinstance(v, dict):
            out.update(str(x) for x in v.keys())
    for k in ("done_dates", "skipped"):
        v = n.get(k)
        if isinstance(v, list):
            out.update(str(x) for x in v)
    return out


def _dict(n, k):
    v = n.get(k)
    return v if isinstance(v, dict) else {}


def _list(n, k):
    v = n.get(k)
    return v if isinstance(v, list) else []


def _ints(v):
    out = []
    for x in v if isinstance(v, list) else []:
        if isinstance(x, bool):
            continue
        if isinstance(x, (int, float)):
            out.append(int(x))
    return out


def _merge_days(a: dict, b: dict, w: dict, l: dict, r: dict) -> None:
    ticks, rstate, dupd = {}, {}, {}
    done, skipped = set(), set()
    a_t, b_t = _dict(a, "ticks"), _dict(b, "ticks")
    a_r, b_r = _dict(a, "rstate"), _dict(b, "rstate")
    a_u, b_u = _dict(a, "day_updated"), _dict(b, "day_updated")
    a_d, b_d = set(map(str, _list(a, "done_dates"))), set(map(str, _list(b, "done_dates")))
    a_s, b_s = set(map(str, _list(a, "skipped"))), set(map(str, _list(b, "skipped")))
    w_is_a = w is a
    for day in sorted(_days(a) | _days(b)):
        ta, tb = instant(a_u.get(day)), instant(b_u.get(day))
        if ta != tb:
            src_a = ta > tb
            T, R, U, D, S = (a_t, a_r, a_u, a_d, a_s) if src_a else (b_t, b_r, b_u, b_d, b_s)
            if day in T:
                ticks[day] = copy.deepcopy(T[day])
            if day in R:
                rstate[day] = copy.deepcopy(R[day])
            if day in U:
                dupd[day] = U[day]
            if day in D:
                done.add(day)
            if day in S:
                skipped.add(day)
        else:
            if day in a_t or day in b_t:
                ticks[day] = sorted(set(_ints(a_t.get(day))) | set(_ints(b_t.get(day))))
            if day in a_d or day in b_d:
                done.add(day)
            if day in a_s or day in b_s:
                skipped.add(day)
            w_r, l_r = (a_r, b_r) if w_is_a else (b_r, a_r)
            if a_r.get(day) == "ack" or b_r.get(day) == "ack":
                rstate[day] = "ack"
            elif day in w_r:
                rstate[day] = copy.deepcopy(w_r[day])
            elif day in l_r:
                rstate[day] = copy.deepcopy(l_r[day])
            w_u, l_u = (a_u, b_u) if w_is_a else (b_u, a_u)
            if day in w_u:
                dupd[day] = w_u[day]
            elif day in l_u:
                dupd[day] = l_u[day]
    r["ticks"] = {k: ticks[k] for k in sorted(ticks)}
    r["rstate"] = {k: rstate[k] for k in sorted(rstate)}
    r["day_updated"] = {k: dupd[k] for k in sorted(dupd)}
    r["done_dates"] = sorted(done)
    r["skipped"] = sorted(skipped)


def merge(A: dict, B: dict, last_sync: int = 0, make_conflicts: bool = False, now: int | None = None) -> dict:
    if now is None:
        now = int(datetime.now(timezone.utc).timestamp() * 1000)
    A = A if isinstance(A, dict) else {}
    B = B if isinstance(B, dict) else {}

    # 1. tombstones
    tomb = {}
    for src in (_dict(A, "deleted"), _dict(B, "deleted")):
        for k, v in src.items():
            k = str(k)
            if k not in tomb or instant(v) > instant(tomb[k]):
                tomb[k] = v

    def notes_of(x):
        out = {}
        for n in _list(x, "notes"):
            if isinstance(n, dict) and isinstance(n.get("id"), str):
                out[n["id"]] = n
        return out

    na, nb = notes_of(A), notes_of(B)
    result = {}
    copies = []
    for nid in list(na.keys()) + [k for k in nb.keys() if k not in na]:
        a, b = na.get(nid), nb.get(nid)
        if a is None or b is None:
            x = a if a is not None else b
            r = copy.deepcopy(x)
            _merge_days(x, x, x, x, r)  # normalise per-day fields
            result[nid] = r
            continue
        ua, ub = instant(a.get("updated") or a.get("created")), instant(b.get("updated") or b.get("created"))
        w, l = (a, b) if ua >= ub else (b, a)
        r = copy.deepcopy(w)
        _merge_days(a, b, w, l, r)
        result[nid] = r
        if make_conflicts and last_sync > 0 and ua > last_sync and ub > last_sync:
            if any(_canon(a.get(k)) != _canon(b.get(k)) for k in CONFLICT_KEYS):
                c = copy.deepcopy(l)
                _merge_days(l, l, l, l, c)
                c["id"] = f"{l['id']}-c{instant(l.get('updated') or l.get('created'))}"
                c["conflict"] = True
                c["conflict_of"] = l["id"]
                copies.append(c)
    for c in copies:
        if c["id"] not in result and c["id"] not in tomb:
            result[c["id"]] = c

    # 3. drop deleted
    out_notes = []
    for nid, n in result.items():
        t = tomb.get(nid)
        if t is not None and instant(t) >= instant(n.get("updated") or n.get("created")):
            continue
        out_notes.append(n)

    # 4. purge old tombstones
    tomb = {k: v for k, v in tomb.items() if instant(v) >= now - PURGE_MS}

    # 5. output
    out = copy.deepcopy({k: v for k, v in A.items() if k not in ("notes", "deleted")})
    out["version"] = 3
    out_notes.sort(key=lambda n: (str(n.get("greg", "")), str(n.get("created", "")), str(n.get("id", ""))))
    out["notes"] = out_notes
    out["deleted"] = {k: tomb[k] for k in sorted(tomb)}
    return out
