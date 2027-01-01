"""Two-hole dry cassettes. Never assume an unconfirmed exchange has succeeded."""

from contextlib import closing
from pathlib import Path
import sqlite3

from ..v2.mission import Mission
from ..v2.plant import Stop, guard


class Magazine:
    def __init__(self, path, count):
        guard(type(count) is int and count >= 0, "stock_size")
        self.path = Path(path)
        with closing(sqlite3.connect(self.path)) as db, db:
            db.execute("""CREATE TABLE IF NOT EXISTS stock(
                box TEXT PRIMARY KEY, bin TEXT UNIQUE NOT NULL, job TEXT UNIQUE, phase INTEGER NOT NULL DEFAULT 0,
                empty_ack TEXT, waste_ack TEXT)""")
            db.execute("""CREATE TABLE IF NOT EXISTS events(
                job TEXT, box TEXT, bin TEXT, action TEXT, hole INTEGER, PRIMARY KEY(job,action,hole))""")
            # A restart may reopen inventory, never mint new stock.
            db.execute(
                "CREATE TABLE IF NOT EXISTS loaded(id INTEGER PRIMARY KEY CHECK(id=1))"
            )
            if db.execute("INSERT OR IGNORE INTO loaded VALUES (1)").rowcount:
                db.executemany(
                    "INSERT INTO stock(box,bin) VALUES(?,?)",
                    [(f"T{i:04}", f"Z{i:04}") for i in range(count)],
                )

    def reserve(self, job):
        guard(isinstance(job, str) and job.strip(), "job")
        with closing(sqlite3.connect(self.path)) as db, db:
            db.execute("BEGIN IMMEDIATE")
            guard(
                not db.execute("SELECT 1 FROM stock WHERE job=?", (job,)).fetchone(),
                "duplicate_job",
            )
            guard(
                not db.execute(
                    "SELECT 1 FROM stock WHERE job IS NOT NULL AND (empty_ack IS NULL OR waste_ack IS NULL)"
                ).fetchone(),
                "exchange_pending",
            )
            pair = db.execute(
                "SELECT box,bin FROM stock WHERE job IS NULL ORDER BY box LIMIT 1"
            ).fetchone()
            guard(pair, "stock_empty")
            db.execute("UPDATE stock SET job=? WHERE box=?", (job, pair[0]))
            db.execute("INSERT INTO events VALUES(?,?,?,'reserve',-1)", (job, *pair))
            return pair

    def record(self, job, pair, action, hole):
        guard(
            type(hole) is int and hole in (0, 1) and action in ("mount", "eject"),
            "invalid_event",
        )
        phase = 2 * hole + int(action == "eject")
        with closing(sqlite3.connect(self.path)) as db, db:
            updated = db.execute(
                "UPDATE stock SET phase=phase+1 WHERE job=? AND box=? AND bin=? AND phase=?",
                (job, *pair, phase),
            )
            guard(updated.rowcount == 1, "stale_stock")
            db.execute(
                "INSERT INTO events VALUES(?,?,?,?,?)", (job, *pair, action, hole)
            )

    def accept(self, job, kind, scan):
        guard(kind in ("empty", "waste"), "destination")
        dest = "box" if kind == "empty" else "bin"
        with closing(sqlite3.connect(self.path)) as db, db:
            db.execute("BEGIN IMMEDIATE")
            row = db.execute(
                f"SELECT {dest},{kind}_ack,phase,box,bin FROM stock WHERE job=?", (job,)
            ).fetchone()
            guard(row and row[2] == 4 and row[0] == scan, "unconfirmed_package")
            if row[1] is not None:
                guard(row[1] == scan, "conflicting_ack")
                return "lookup"
            db.execute(f"UPDATE stock SET {kind}_ack=? WHERE job=?", (scan, job))
            db.execute(
                "INSERT INTO events VALUES(?,?,?,?,-1)", (job, row[3], row[4], kind)
            )
            return "accepted"

    def events(self):
        with closing(sqlite3.connect(self.path)) as db:
            db.row_factory = sqlite3.Row
            return [
                dict(row) for row in db.execute("SELECT * FROM events ORDER BY rowid")
            ]


class Order(Mission):
    """Bind the physical contact transitions to the cassette present at this station."""

    def __init__(self, seed, mode, step, magazine):
        self.magazine = magazine
        self.order = f"{seed}/{mode}"
        self.package = None
        super().__init__(seed, mode, step, True)

    def tools(self, transfer):
        if self.magazine:
            self.package = self.magazine.reserve(self.order)
            self.log("cassette", box=self.package[0], bin=self.package[1])
        super().tools(transfer)
        if self.magazine:
            guard(
                self.holes == ["spent", "spent"]
                and self.bin == ["tip0", "tip1"]
                and not any(self.d.eq_active),
                "incomplete_return",
            )
            for kind, code in zip(("empty", "waste"), self.package, strict=True):
                self.magazine.accept(self.order, kind, code)
                self.log("retire", kind_of_package=kind, scan=code)

    def log(self, kind, **fields):
        if self.magazine and kind in ("mount", "eject"):
            i = fields.get("hole") if kind == "mount" else int(fields["tip"][-1])
            mounted = kind == "mount"
            guard(
                bool(self.d.eq_active[self.m.equality(f"socket{i}").id]) == mounted,
                "socket",
            )
            guard(
                self.touches(f"tip{i}", f"nose{i}" if mounted else f"waste{i}"),
                "missing_contact",
            )
            self.magazine.record(self.order, self.package, kind, i)
            fields.update(box=self.package[0], waste=self.package[1])
        super().log(kind, **fields)


def challenges(db):
    m = Magazine(db, 1)
    pair = m.reserve("trial")
    cases = {}

    def refuse(label, reason, fn, *args):
        before = m.events()
        try:
            fn(*args)
        except Stop as e:
            cases[label] = str(e)
            if str(e) == reason and before == m.events():
                return
        raise ValueError(label)

    refuse(
        "wrong_box", "stale_stock", m.record, "trial", ("other", pair[1]), "mount", 0
    )
    refuse("wrong_hole", "stale_stock", m.record, "trial", pair, "mount", 1)
    for i in (0, 1):
        m.record("trial", pair, "mount", i)
        refuse(f"duplicate_{i}", "stale_stock", m.record, "trial", pair, "mount", i)
        m.record("trial", pair, "eject", i)
    m.accept("trial", "empty", pair[0])
    refuse("foreign_bin", "unconfirmed_package", m.accept, "trial", "waste", "other")
    m = Magazine(db, 1)
    refuse("no_receipt", "exchange_pending", m.reserve, "next")
    m.accept("trial", "waste", pair[1])
    m = Magazine(db, 1)
    cases["lost_ack"] = m.accept("trial", "waste", pair[1])
    refuse("exhausted", "stock_empty", m.reserve, "next")
    refuse("repeat", "duplicate_job", m.reserve, "trial")
    if len(m.events()) != 7 or cases["lost_ack"] != "lookup":
        raise ValueError("duplicate exchange")
    return cases
