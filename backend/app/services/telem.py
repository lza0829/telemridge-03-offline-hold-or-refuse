from __future__ import annotations
import sqlite3
from app.services.common import now

OFFLINE_PENDING = "待补"
OFFLINE_REJECT = "拒收"

_OFFLINE_MODE_ALIASES = {
    "待补": OFFLINE_PENDING,
    "进待补": OFFLINE_PENDING,
    "入待补": OFFLINE_PENDING,
    "拒收": OFFLINE_REJECT,
    "直接拒收": OFFLINE_REJECT,
    "拒绝": OFFLINE_REJECT,
}


def normalize_offline_mode(value: str | None) -> str:
    """把界面上的断线处置口径归一到两个稳定值：待补 / 拒收。"""
    if value is None:
        return OFFLINE_PENDING
    return _OFFLINE_MODE_ALIASES.get(str(value).strip(), OFFLINE_PENDING)


def get_policy(conn: sqlite3.Connection) -> sqlite3.Row:
    return conn.execute("SELECT * FROM policy WHERE id=1").fetchone()


def active_depth(conn: sqlite3.Connection) -> int:
    """产品口径：深度计入「在缓 + 待补」，但待补永远不会被写成在缓。"""
    row = conn.execute(
        "SELECT COUNT(*) AS c FROM buffer_rows WHERE status IN ('在缓','待补')"
    ).fetchone()
    return int(row["c"] or 0)


def buffered_depth(conn: sqlite3.Connection) -> int:
    row = conn.execute(
        "SELECT COUNT(*) AS c FROM buffer_rows WHERE status='在缓'"
    ).fetchone()
    return int(row["c"] or 0)


def pending_depth(conn: sqlite3.Connection) -> int:
    row = conn.execute(
        "SELECT COUNT(*) AS c FROM buffer_rows WHERE status='待补'"
    ).fetchone()
    return int(row["c"] or 0)


def next_seq(conn: sqlite3.Connection, device_id: int) -> int:
    row = conn.execute(
        "SELECT COALESCE(MAX(seq),0) AS m FROM buffer_rows WHERE device_id=?",
        (device_id,),
    ).fetchone()
    return int(row["m"] or 0) + 1


def add_event(conn: sqlite3.Connection, device_id: int | None, kind: str, detail: str) -> None:
    conn.execute(
        "INSERT INTO events(device_id, kind, detail, at) VALUES (?,?,?,?)",
        (device_id, kind, detail, now()),
    )


def get_disconnect(conn: sqlite3.Connection, device_id: int) -> sqlite3.Row | None:
    return conn.execute(
        "SELECT * FROM disconnects WHERE device_id=?", (device_id,)
    ).fetchone()


def is_offline(conn: sqlite3.Connection, device_id: int) -> bool:
    """离线标志以端名册的在线态为钉死依据，断线签的断线起同样视为离线。

    两条线索任一成立即按离线处置，避免「端名册说离线、断线签却当在线」
    两边各自算对。
    """
    dev = conn.execute(
        "SELECT online FROM devices WHERE id=?", (device_id,)
    ).fetchone()
    if dev is None:
        return False
    if dev["online"] == "否":
        return True
    disc = get_disconnect(conn, device_id)
    return bool(disc and disc["since"])


def sync_pending(conn: sqlite3.Connection, device_id: int) -> int:
    """把断线签积压钉到该端真实的待补行数，杜绝计数器与补传窗分家。"""
    n = int(
        conn.execute(
            "SELECT COUNT(*) AS c FROM buffer_rows WHERE device_id=? AND status='待补'",
            (device_id,),
        ).fetchone()["c"]
        or 0
    )
    row = conn.execute(
        "SELECT device_id FROM disconnects WHERE device_id=?", (device_id,)
    ).fetchone()
    if row is None:
        conn.execute(
            "INSERT INTO disconnects(device_id, since, pending) VALUES (?,?,?)",
            (device_id, None, n),
        )
    else:
        conn.execute(
            "UPDATE disconnects SET pending=? WHERE device_id=?", (n, device_id)
        )
    return n


def pending_counts(conn: sqlite3.Connection) -> dict:
    """断线签积压（计数器）与补传窗列表条数（待补行）必须同源同理。"""
    counter = int(
        conn.execute(
            "SELECT COALESCE(SUM(pending),0) AS c FROM disconnects"
        ).fetchone()["c"]
        or 0
    )
    window = int(
        conn.execute(
            "SELECT COUNT(*) AS c FROM buffer_rows WHERE status='待补'"
        ).fetchone()["c"]
        or 0
    )
    return {
        "pending_counter": counter,
        "window_rows": window,
        "consistent": counter == window,
    }


def refresh_verify(conn: sqlite3.Connection) -> None:
    pol = get_policy(conn)
    depth = active_depth(conn)
    online = conn.execute("SELECT COUNT(*) AS c FROM devices WHERE online='是'").fetchone()["c"]
    counts = pending_counts(conn)
    acked = conn.execute("SELECT COUNT(*) AS c FROM acks").fetchone()["c"]
    proj = (
        f"深度={depth}/{pol['buffer_cap']};软={pol['soft_water']};硬={pol['hard_water']};"
        f"背压={pol['backpressure']};稀样每{pol['downsample_n']}条;"
        f"在线端={online};断线积压={counts['pending_counter']};"
        f"补传条数={counts['window_rows']};积压一致={'是' if counts['consistent'] else '否'};"
        f"断线处置={normalize_offline_mode(pol['offline_mode'])};回执数={acked}"
    )
    conn.execute("DELETE FROM verify_proj")
    conn.execute(
        "INSERT INTO verify_proj(kind, projection, at) VALUES (?,?,?)",
        ("综合", proj, now()),
    )


def should_downsample(conn: sqlite3.Connection, device_id: int, seq: int) -> bool:
    pol = get_policy(conn)
    n = max(1, int(pol["downsample_n"]))
    if pol["backpressure"] != "降采样":
        return False
    return seq % n != 1


def admit_sample(conn: sqlite3.Connection, device_id: int, payload: str) -> dict:
    pol = get_policy(conn)
    if pol["frozen"] == "是":
        return {"ok": False, "reason": "策略冻结", "status": "拒收"}

    dev = conn.execute(
        "SELECT id, online FROM devices WHERE id=?", (device_id,)
    ).fetchone()
    if dev is None:
        return {"ok": False, "reason": "无此端", "status": "拒收"}

    seq = next_seq(conn, device_id)

    # 离线钉死后，新采样只走一条臂：进待补，或直接拒收。二者互斥。
    # 离线裁决先于硬水位/背压，避免用「硬水位挤旧」之类替本笔翻案。
    if is_offline(conn, device_id):
        mode = normalize_offline_mode(pol["offline_mode"])
        if mode == OFFLINE_REJECT:
            add_event(
                conn,
                device_id,
                "断线拒收",
                f"seq={seq}|payload_len={len(payload)}",
            )
            refresh_verify(conn)
            return {
                "ok": False,
                "reason": "断线拒收",
                "status": OFFLINE_REJECT,
                "seq": seq,
                "offline": True,
            }
        # 进待补臂：本笔必须进入待补态，不得落在在缓。
        conn.execute(
            "INSERT INTO buffer_rows(device_id, seq, payload, status, at, admitted_offline) "
            "VALUES (?,?,?, '待补', ?, '是')",
            (device_id, seq, payload, now()),
        )
        disc = get_disconnect(conn, device_id)
        if disc is None:
            conn.execute(
                "INSERT INTO disconnects(device_id, since, pending) VALUES (?,?,1)",
                (device_id, now()),
            )
        else:
            conn.execute(
                "UPDATE disconnects SET since=COALESCE(since, ?) WHERE device_id=?",
                (now(), device_id),
            )
        # 积压由待补行数回推，保证断线签与补传窗永远同源。
        sync_pending(conn, device_id)
        add_event(conn, device_id, "断线入待补", f"seq={seq}")
        refresh_verify(conn)
        disc = get_disconnect(conn, device_id)
        return {
            "ok": True,
            "reason": "断线入待补",
            "status": "待补",
            "seq": seq,
            "depth": active_depth(conn),
            "pending": int(disc["pending"] if disc else 1),
            "offline": True,
        }

    # 在线端：不受离线标志影响，在线态在写入前后保持不变。
    depth = active_depth(conn)
    if depth >= int(pol["hard_water"]):
        mode = pol["backpressure"]
        if mode == "丢弃":
            add_event(conn, device_id, "背压丢弃", f"seq={seq}|depth={depth}")
            refresh_verify(conn)
            return {"ok": False, "reason": "硬水位丢弃", "status": "丢弃", "seq": seq}
        if mode == "降采样" and should_downsample(conn, device_id, seq):
            add_event(conn, device_id, "稀样跳过", f"seq={seq}")
            refresh_verify(conn)
            return {"ok": False, "reason": "稀样跳过", "status": "稀样", "seq": seq}
        if mode == "拒收":
            add_event(conn, device_id, "背压拒收", f"seq={seq}|depth={depth}")
            refresh_verify(conn)
            return {"ok": False, "reason": "硬水位拒收", "status": "拒收", "seq": seq}

    conn.execute(
        "INSERT INTO buffer_rows(device_id, seq, payload, status, at, admitted_offline) "
        "VALUES (?,?,?, '在缓', ?, '否')",
        (device_id, seq, payload, now()),
    )
    add_event(conn, device_id, "入缓", f"seq={seq}|在缓")
    refresh_verify(conn)
    return {
        "ok": True,
        "reason": "已入缓",
        "status": "在缓",
        "seq": seq,
        "depth": active_depth(conn),
        "offline": False,
    }
