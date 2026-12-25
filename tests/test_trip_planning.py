import http.client
import tempfile
import threading
import unittest
from pathlib import Path
from urllib.parse import urlencode
from http.server import ThreadingHTTPServer

import app


class TripPlanningTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.old_path = app.DB_PATH
        app.DB_PATH = Path(self.temp.name) / "test.db"
        app.init_db()
        self.server = ThreadingHTTPServer(("127.0.0.1", 0), app.Handler)
        self.thread = threading.Thread(target=self.server.serve_forever, daemon=True)
        self.thread.start()
        with app.db() as c:
            self.pid = c.execute("SELECT id FROM plans ORDER BY id LIMIT 1").fetchone()[0]

    def tearDown(self):
        self.server.shutdown()
        self.server.server_close()
        self.thread.join()
        app.DB_PATH = self.old_path
        self.temp.cleanup()

    def request(self, path, data=None):
        conn = http.client.HTTPConnection("127.0.0.1", self.server.server_port)
        try:
            body = urlencode(data) if data is not None else None
            headers = {"Content-Type": "application/x-www-form-urlencoded"} if body else {}
            conn.request("POST" if data is not None else "GET", path, body, headers)
            response = conn.getresponse()
            return response.status, response.read().decode("utf-8")
        finally:
            conn.close()

    def ids(self):
        with app.db() as c:
            return [a["id"] for a in app.read_stops(c, self.pid)]

    def test_optimization_keeps_all_stops_and_get_is_read_only(self):
        before = self.ids()
        with app.db() as c:
            ordered = app.optimize_stops(c, self.pid)
            self.assertEqual(set(before), {a["id"] for a in ordered})
        saved = self.ids()
        self.assertEqual(len(saved), len(before))
        self.assertEqual(self.request(f"/plans/{self.pid}")[0], 200)
        self.assertEqual(self.ids(), saved)

    def test_edit_budget_and_reject_invalid_values(self):
        data = dict(title="测试行程", travel_date="2027-01-01", budget="300", extra_cost="120.50", notes="备注")
        self.assertEqual(self.request(f"/plans/{self.pid}/edit", data)[0], 303)
        status, body = self.request(f"/plans/{self.pid}")
        self.assertEqual(status, 200)
        self.assertIn("120.50", body)
        self.assertIn("剩余预算", body)
        data["extra_cost"] = "nan"
        self.assertEqual(self.request(f"/plans/{self.pid}/edit", data)[0], 400)

    def test_reorder_remove_and_save_mode(self):
        ids = self.ids()
        self.assertGreaterEqual(len(ids), 2)
        path = f"/plans/{self.pid}/stops"
        self.assertEqual(self.request(path, dict(attraction_id=ids[1], action="up"))[0], 303)
        self.assertEqual(self.ids()[:2], [ids[1], ids[0]])
        self.assertEqual(self.request(path, dict(attraction_id=ids[1], action="remove"))[0], 303)
        self.assertNotIn(ids[1], self.ids())
        self.assertEqual(self.request(path, dict(attraction_id=999999, action="remove"))[0], 400)
        self.assertEqual(self.request(f"/plans/{self.pid}/replan", dict(start_time="10:00", mode="walk", use_saved="1"))[0], 303)
        with app.db() as c:
            self.assertEqual(c.execute("SELECT route_mode FROM plans WHERE id=?", (self.pid,)).fetchone()[0], "walk")

    def test_main_pages(self):
        for path in ["/", "/attractions", "/plans", "/plans/new", "/analytics", "/recommendations", f"/plans/{self.pid}/edit"]:
            with self.subTest(path=path):
                self.assertEqual(self.request(path)[0], 200)

    def test_two_opt_and_opening_window(self):
        stops=[dict(id=i,longitude=x,latitude=y,visit_hours=1,opens_at="10:00",closes_at="17:00")
               for i,(x,y) in enumerate([(0,0),(1,1),(0,1),(1,0)],1)]
        improved=app.improve_route(stops)
        def length(route):
            return sum(app.distance_km(a,b) for a,b in zip(route,route[1:]))
        self.assertEqual(improved[0]["id"],1)
        self.assertLess(length(improved),length(stops))
        timeline,_=app.schedule_stops(stops[:1],start_time="09:00")
        self.assertEqual(timeline[0]["arrival"],"10:00")
        stops[0]["visit_hours"]=12
        timeline,_=app.schedule_stops(stops[:1])
        self.assertTrue(timeline[0]["warning"])

    def test_opening_hours_and_export(self):
        with app.db() as c:
            aid=c.execute("SELECT id FROM attractions ORDER BY id LIMIT 1").fetchone()[0]
        data=dict(name="开放测试",city="武汉",ticket="10",visit_hours="1",opens_at="10:00",closes_at="16:00")
        self.assertEqual(self.request("/attractions/new",data)[0],303)
        data["name"]="错误时间"; data["closes_at"]="09:00"
        self.assertEqual(self.request("/attractions/new",data)[0],400)
        status,body=self.request(f"/plans/{self.pid}/export")
        self.assertEqual(status,200)
        self.assertIn("景点",body)
        self.assertIn("路线示意图",self.request(f"/plans/{self.pid}")[1])


if __name__ == "__main__":
    unittest.main()
