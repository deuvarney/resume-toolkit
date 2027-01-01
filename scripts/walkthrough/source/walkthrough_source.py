"""Made-up jobs for the visual walkthrough: they go through the real checks and scorers, with no network."""

import os
import time

from rtk_core.api import Page, Source

# title, company, location, salary, description lines
JOBS = [
    ("Staff Software Engineer", "Acme Corp", "United States", "$180K-$240K",
     ["## About the role", "Build our platform.", "## Requirements", "5 years of React, TypeScript and AWS.",
      "PostgreSQL and Node.js experience."]),
    ("Senior Frontend Engineer", "Globex", "United States", "$160K-$200K",
     ["## Requirements", "React and TypeScript, HTML and CSS.", "## Nice to have", "Kafka, GCP."]),
    ("Full Stack Engineer", "Hooli", "United States", "",
     ["## Requirements", "Python, Django and React.", "Docker."]),
    ("Senior Software Engineer, Platform", "Initech", "United States", "$150K-$170K",
     ["## Requirements", "Java services, REST APIs and SQL."]),
    ("Senior Backend Engineer", "Umbrella Health", "United States", "$170K-$210K",
     ["## Requirements", "Strong experience with Rust is required.", "AWS."]),
    ("Software Engineer", "Soylent", "London, United Kingdom", "",
     ["## Requirements", "React."]),
]


class Walkthrough(Source):
    name = "walkthrough"
    api = 1
    description = "Made-up jobs for the visual walkthrough (no network)"
    terms = "Made-up data; no requests."
    defaults: dict = {}

    def summary(self, days):
        return "made-up jobs"

    def pages(self, days, max_pages):
        jobs = []
        for n, (title, company, location, salary, _) in enumerate(JOBS):
            jobs.append({"id": f"walkthrough:{n}", "source": self.name, "title": title, "company": company,
                         "url": f"https://example.com/jobs/{n}", "location": location,
                         "workplace": "Remote", "level": "", "salary": salary, "posted": "0 Minutes Ago",  # on the run's own day: two hours old is yesterday, just after midnight
                         "top_skills": "", "industries": [], "is_us": "United States" in location})
        yield Page(1, 1, jobs)

    def details(self, job):
        time.sleep(float(os.environ.get("WALKTHROUGH_DELAY", "0")))  # slow enough to watch and stop a run
        return list(JOBS[int(job["id"].split(":")[1])][4]), {}
