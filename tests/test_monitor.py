import unittest, csv, io
from monitor import Monitor
from connectivity import demo
from storage import Store
ok = demo('normal')
down = demo('offline')
local = demo('local')

class Tests(unittest.TestCase):

    def setUp(self):
        self.m = Monitor(Store(':memory:'))
        self.t = 100

    def tick(self, x):
        self.t += 1
        return self.m.tick(self.t, x)

    def test_normal(self):
        self.assertEqual(self.tick(ok)['status'], 'CONNECTED')

    def test_one_ping(self):
        self.assertEqual(self.tick((True, [(False, None), (True, 24)], ok[2]))['status'], 'DEGRADED')

    def test_one_http(self):
        self.assertEqual(self.tick((True, ok[1], [(True, False), (True, True)]))['status'], 'DEGRADED')

    def test_two_http(self):
        self.assertEqual(self.tick((True, ok[1], [(True, False)] * 2))['status'], 'DEGRADED')

    def test_router_up(self):
        self.tick(down)
        self.assertEqual(self.tick(down)['status'], 'INTERNET UNAVAILABLE')

    def test_router_down(self):
        self.tick(local)
        self.assertEqual(self.tick(local)['status'], 'LOCAL NETWORK UNAVAILABLE')

    def test_dns(self):
        self.assertEqual(self.tick((True, ok[1], down[2]))['status'], 'DEGRADED')

    def test_short(self):
        self.tick(ok)
        self.tick(down)
        self.assertEqual(self.tick(ok)['count'], 0)

    def test_missing(self):
        r = self.tick((None, [(None, None)] * 2, ok[2]))
        self.assertEqual((r['loss'], r['latency'], r['router']), ('N/A', 'N/A', None))

    def test_repeat_csv_timer(self):
        for i in range(2):
            self.tick(down)
            r = self.tick(down)
            s = self.tick(down)
            self.assertEqual(s['event'], r['event'])
            self.assertEqual(s['rows'][0][2], 1)
            self.assertEqual(self.tick(ok)['alert'], 'Connection Restored')
        self.assertEqual(len(list(csv.reader(io.StringIO(self.m.db.export(self.t))))), 3)
