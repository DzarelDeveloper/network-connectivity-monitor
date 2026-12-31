from collections import deque
from statistics import mean


class Monitor:
    def __init__(self, db):
        self.db = db
        self.status = "CHECKING"
        self.failures = 0
        self.samples = deque(maxlen=20)
        self.history = deque(maxlen=34)
        self.since = self.alert_time = 0
        self.alert = ""

    def tick(self, t, data):
        router, pings, web = data
        dns, http = zip(*web)
        values = [ok for ok, _ in pings if ok is not None]
        times = [ms for ok, ms in pings if ok and ms is not None]
        self.samples.extend(values)
        good = any(http) or any(values)
        # Both external checks must fail. Missing tools are not failed probes.
        failed = all(d is False or h is False for d, h in web) and not good
        self.failures = self.failures + 1 if failed else 0
        status = "DEGRADED"
        before = self.status.endswith("UNAVAILABLE")
        if all(http) and all(values) and router is not False:
            status = "CONNECTED"
        elif before and not good:
            status = self.status
        elif self.failures >= 2:
            status = ("LOCAL NETWORK UNAVAILABLE" if router is False
                      else "INTERNET UNAVAILABLE")
        if status != self.status:
            after = status.endswith("UNAVAILABLE")
            if before != after:
                self.alert = "Connection Lost" if after else "Connection Restored"
                self.alert_time = t
            self.status = status
            self.since = t
            self.db.change(t, status)
        self.history.append(status)
        loss = f"{100 * (1-mean(self.samples)):.0f}%" if values else "N/A"
        return dict(status=status, since=self.since, at=t, router=router,
                    dns=dns, http=http, icmp=[x for x, _ in pings],
                    latency=f"{mean(times):.1f} ms" if times else "N/A",
                    loss=loss, history=list(self.history), alert=self.alert,
                    event=self.alert_time, count=self.db.count(), rows=self.db.rows(t, 5))
