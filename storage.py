import csv
import io
import sqlite3


class Store:
    def __init__(self, path):
        self.db = sqlite3.connect(path)
        with self.db:
            self.db.execute("CREATE TABLE IF NOT EXISTS events(start INTEGER,end INTEGER,status TEXT)")
            self.db.execute("CREATE TABLE IF NOT EXISTS ticks(id INTEGER PRIMARY KEY,t INTEGER)")
            self.db.execute("UPDATE events SET end=max(start,coalesce((SELECT max(t) FROM ticks),start)) WHERE end IS NULL")

    def heartbeat(self, t):
        with self.db:
            self.db.execute("INSERT OR REPLACE INTO ticks VALUES(1,?)", (t,))

    def change(self, t, status):
        with self.db:
            self.db.execute("UPDATE events SET end=max(start,?) WHERE end IS NULL", (t,))
            self.db.execute("INSERT INTO events VALUES(?,NULL,?)", (t, status))

    def count(self):
        return self.db.execute("SELECT count(*) FROM events WHERE status LIKE '%UNAVAILABLE'").fetchone()[0]

    def rows(self, t, limit=-1):
        return self.db.execute(
            "SELECT start,end,max(0,coalesce(end,?)-start),status FROM events "
            "WHERE status LIKE '%UNAVAILABLE' ORDER BY rowid DESC LIMIT ?", (t, limit)).fetchall()

    def export(self, t):
        buf = io.StringIO()
        writer = csv.writer(buf)
        writer.writerow(["start_unix", "end_unix", "seconds", "status"])
        writer.writerows(self.rows(t))
        return buf.getvalue()
