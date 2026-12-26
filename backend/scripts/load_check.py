"""Locust profile for the loopback-only disposable test instance."""
from locust import HttpUser, between, events, task


class Workspace(HttpUser):
    wait_time = between(0.04, 0.12)

    @task
    def read_workspace(self):
        for path in ("/folders/", "/folders/1/tasks/", "/folders/1/notes/",
                     "/folders/1/resources/", "/folders/1/history/?summaries=true&limit=21"):
            self.client.get(path, headers={"Authorization": "Bearer fixture"})


@events.quitting.add_listener
def check_latency(environment, **kwargs):
    stats = environment.stats
    if (stats.total.num_failures or len(stats.entries) != 5 or
            any(row.num_requests < 20 or row.get_response_time_percentile(0.95) >= 300
                for row in stats.entries.values())):
        environment.process_exit_code = 1
