from locust import HttpUser, task, between

class LoadTestUser(HttpUser):
    host = "http://127.0.0.1:5000"  
    wait_time = between(1, 3)  # Simulate user wait time

    @task
    def test_generate(self):
        headers = {"Content-Type": "application/json"}
        payload = {"message": "Test Load Performance", "model": "gemini-pro"}
        self.client.post("/generate", json=payload, headers=headers)
