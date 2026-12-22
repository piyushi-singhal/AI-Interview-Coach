"""End-to-end smoke test against a running stack (Spec §18.3).

Usage: BASE_URL=http://localhost:8080/api python scripts/smoke_e2e.py
Works with LLM_DEFAULT_PROVIDER=fake (no keys) and with real providers.
"""

from __future__ import annotations

import os
import sys
import uuid

import httpx

BASE_URL = os.environ.get("BASE_URL", "http://localhost:8080/api").rstrip("/")
ANSWER = (
    "I built a payments service in Python with FastAPI and Postgres and owned the retry logic. "
    "We verified it with load tests at two thousand requests per second and saw no duplicate charges "
    "over a week of canary traffic, then rolled it out after reviewing the error budget with on-call."
)


def check(cond: bool, msg: str) -> None:
    if not cond:
        print(f"FAIL: {msg}", file=sys.stderr)
        sys.exit(1)
    print(f"ok   {msg}")


def main() -> None:
    with httpx.Client(base_url=BASE_URL, timeout=120) as c:
        r = c.get("/health")
        check(r.status_code == 200 and r.json()["status"] == "ok", "health")
        email = f"smoke-{uuid.uuid4().hex[:10]}@example.com"
        r = c.post(
            "/auth/register",
            json={"name": "Smoke Test", "email": email, "password": "smoke-password"},
        )
        check(r.status_code == 201, "register")
        h = {"Authorization": f"Bearer {r.json()['access_token']}"}
        r = c.post(
            "/sessions",
            json={
                "role": "Backend Engineer",
                "experience_level": "mid",
                "interview_type": "mixed",
                "difficulty": "medium",
                "config": {"num_questions": 4, "max_total_follow_ups": 2},
            },
            headers=h,
        )
        check(r.status_code == 201, "create session")
        sid = r.json()["id"]
        check(c.post(f"/sessions/{sid}/analyze-role", headers=h).status_code == 200, "analyze role")
        r = c.post(f"/sessions/{sid}/blueprint", headers=h)
        check(r.status_code == 200 and r.json()["total_questions"] == 4, "blueprint")
        r = c.post(f"/sessions/{sid}/start", headers=h)
        check(r.status_code == 201, "start")
        nxt = r.json()
        for _ in range(20):
            r = c.post(
                f"/sessions/{sid}/turns",
                json={"turn_id": nxt["turn_id"], "candidate_text": ANSWER},
                headers=h,
            )
            check(r.status_code == 200, f"turn {nxt['turn_no']}")
            nxt = r.json()["next"]
            if r.json()["session"]["completed"]:
                break
        check(nxt["message_type"] == "closing", "interview completed")
        r = c.post(f"/sessions/{sid}/report", headers=h)
        report = r.json()
        check(r.status_code == 201 and 1 <= report["overall_score"] <= 5, "report generated")
        for key in (
            "category_scores",
            "competency_scores",
            "strengths",
            "action_plan",
            "disclaimer",
            "coverage",
        ):
            check(key in report, f"report has {key}")
        check(c.get("/analytics/sessions", headers=h).status_code == 200, "analytics")
        check(c.delete("/auth/me", headers=h).status_code == 204, "cleanup")
    print("SMOKE TEST PASSED")


if __name__ == "__main__":
    main()
