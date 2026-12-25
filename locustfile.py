"""Read-only Locust workload for the local QingTrip demo site."""
from locust import HttpUser, between, task


class TripPlannerVisitor(HttpUser):
    # Pace requests like a person browsing instead of flooding the local demo.
    wait_time = between(0.5, 1.5)

    @task(4)
    def home(self):
        self.client.get("/", name="首页")

    @task(3)
    def attractions(self):
        self.client.get("/attractions", name="景点库")

    @task(2)
    def plans(self):
        self.client.get("/plans", name="行程列表")

    @task(1)
    def analytics(self):
        self.client.get("/analytics", name="数据分析")
