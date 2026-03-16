from collections import defaultdict
from datetime import datetime


def _build_user_map(issues: list[dict]) -> dict[str, list[float]]:
    user_map: dict[str, list[float]] = defaultdict(list)
    for issue in issues:
        assignees = issue["assignees"]
        if not assignees:
            continue
        split_duration = issue["duration_days"] / len(assignees)
        for login in assignees:
            user_map[login].append(split_duration)
    return user_map


def summary_per_user(issues: list[dict]) -> dict[str, dict]:
    user_map = _build_user_map(issues)
    result = {}
    for user, durations in user_map.items():
        count = len(durations)
        result[user] = {
            "num_issues": count,
            "avg_duration_days": round(sum(durations) / count, 2),
            "total_duration_days": round(sum(durations), 2),
        }
    return result


def story_points_per_user(issues: list[dict]) -> dict[str, dict[str, float]]:
    assigned: dict[str, float] = defaultdict(float)
    completed: dict[str, float] = defaultdict(float)

    for issue in issues:
        sp = issue.get("story_points")
        assignees = issue.get("assignees") or []
        if sp is None or not assignees:
            continue

        share = float(sp) / len(assignees)
        for user in assignees:
            assigned[user] += share
            if issue.get("status") == "closed":
                completed[user] += share

    users = sorted(set(assigned) | set(completed))
    return {
        user: {
            "assigned_story_points": round(assigned.get(user, 0.0), 2),
            "completed_story_points": round(completed.get(user, 0.0), 2),
        }
        for user in users
    }


def filter_issues_for_viewer(
    issues: list[dict],
    opened_from: datetime | None,
    closed_before: datetime | None,
    status_filter: str = "all",
) -> list[dict]:
    filtered: list[dict] = []
    for issue in issues:
        status = issue.get("status")

        if opened_from and issue["created_at"] < opened_from:
            continue

        if status_filter == "open" and status != "open":
            continue

        if status_filter == "closed" and status != "closed":
            continue

        if status == "open":
            filtered.append(issue)
            continue

        closed_at = issue.get("closed_at")
        if not closed_at:
            continue
        if closed_before and closed_at > closed_before:
            continue
        filtered.append(issue)

    return filtered


def deviation_rows(
    issues_by_id: dict[int, dict | None],
    targets: list[tuple[int, datetime]],
) -> list[dict]:
    rows = []
    for issue_id, expected_close in targets:
        issue = issues_by_id.get(issue_id)
        if not issue:
            rows.append(
                {
                    "issue_id": issue_id,
                    "title": "No encontrada",
                    "closed_at": None,
                    "expected_close": expected_close,
                    "deviation_days": None,
                    "status": "not_found",
                }
            )
            continue

        closed_at = issue.get("closed_at")
        if not closed_at:
            rows.append(
                {
                    "issue_id": issue_id,
                    "title": issue.get("title", ""),
                    "closed_at": None,
                    "expected_close": expected_close,
                    "deviation_days": None,
                    "status": "open",
                }
            )
            continue

        rows.append(
            {
                "issue_id": issue_id,
                "title": issue.get("title", ""),
                "closed_at": closed_at,
                "expected_close": expected_close,
                "deviation_days": round((closed_at - expected_close).total_seconds() / 86400, 2),
                "status": "closed",
            }
        )

    return rows
