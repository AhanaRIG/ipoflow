"""Virtual investors: register, log in, apply once, then poll their status.

Run:  locust -f loadtest/locustfile.py --host http://localhost:8000
Then open http://localhost:8089, or run headless:
  locust -f loadtest/locustfile.py --host http://localhost:8000 --headless -u 200 -r 20 -t 2m \
      --csv loadtest/results/run1

Tip: report both concurrent users AND the measured requests/second. They are not the same.
Note: password hashing (PBKDF2) is deliberately CPU-heavy, so register/login will be a
bottleneck long before the apply endpoint is. That is a real finding worth documenting.
"""
import uuid

from locust import HttpUser, between, task


class Investor(HttpUser):
    wait_time = between(1, 3)

    def on_start(self):
        email = f"load-{uuid.uuid4().hex[:12]}@example.com"
        password = "Passw0rd!load"
        self.client.post(
            "/auth/register",
            json={"email": email, "full_name": "Load Tester", "password": password},
            name="POST /auth/register",
        )
        login = self.client.post(
            "/auth/login", json={"email": email, "password": password}, name="POST /auth/login"
        )
        self.headers = {"Authorization": f"Bearer {login.json()['access_token']}"}
        ipos = self.client.get("/ipos", name="GET /ipos").json()
        self.ipo = next(i for i in ipos if not i["is_closed"])
        self.idempotency_key = str(uuid.uuid4())
        self.application_id = None

    @task(1)
    def apply(self):
        # Re-sending the same key is a deliberate retry: the server must replay, not duplicate.
        response = self.client.post(
            "/applications",
            json={
                "ipo_id": self.ipo["id"],
                "lots": 1,
                "bid_price": self.ipo["price_max"],
                "upi_id": "loadtest@okbank",
            },
            headers={**self.headers, "Idempotency-Key": self.idempotency_key},
            name="POST /applications",
        )
        if response.status_code in (200, 201):
            self.application_id = response.json()["id"]

    @task(5)
    def poll_status(self):
        if self.application_id:
            self.client.get(
                f"/applications/{self.application_id}",
                headers=self.headers,
                name="GET /applications/{id}",
            )
