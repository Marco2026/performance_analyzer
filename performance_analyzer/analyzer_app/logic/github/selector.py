from collections import defaultdict
from datetime import datetime


def _build_lead_time_map(issues: list[dict]) -> dict[str, list[float]]:
    user_map: dict[str, list[float]] = defaultdict(list)
    for issue in issues:
        assignees = issue.get("assignees") or []
        cycle_split = issue.get("cycle_time_days_by_user") or {}

        if issue.get("status") == "closed" and cycle_split:
            effective_assignees = sorted(str(user) for user in cycle_split.keys())
        else:
            effective_assignees = [str(user) for user in assignees]

        if not effective_assignees:
            continue
        split_lead_time = float(issue.get("lead_time_days") or 0.0) / len(effective_assignees)
        for login in effective_assignees:
            user_map[login].append(split_lead_time)
    return user_map


def _build_cycle_time_map(issues: list[dict]) -> dict[str, list[float]]:
    user_map: dict[str, list[float]] = defaultdict(list)
    for issue in issues:
        cycle_split = issue.get("cycle_time_days_by_user") or {}
        for login, cycle_days in cycle_split.items():
            user_map[str(login)].append(float(cycle_days))
    return user_map


def summary_per_user(issues: list[dict], sort_alphabetically: bool = True) -> dict[str, dict]:
    lead_map = _build_lead_time_map(issues)
    cycle_map = _build_cycle_time_map(issues)
    users = sorted(set(lead_map) | set(cycle_map))
    result = {}
    for user in users:
        lead_times = lead_map.get(user, [])
        cycle_times = cycle_map.get(user, [])
        lead_count = len(lead_times)
        cycle_count = len(cycle_times)
        total_lead = float(sum(lead_times))
        total_cycle = float(sum(cycle_times))
        result[user] = {
            "num_issues": max(lead_count, cycle_count),
            "avg_lead_time_days": round(total_lead / lead_count, 2) if lead_count else 0.0,
            "total_lead_time_days": round(total_lead, 2),
            "avg_cycle_time_days": round(total_cycle / cycle_count, 2) if cycle_count else 0.0,
            "total_cycle_time_days": round(total_cycle, 2),
        }

    if not sort_alphabetically:
        result = dict(sorted(result.items(), key=lambda x: x[1].get("total_cycle_time_days", 0)))

    return result


def story_points_per_user(issues: list[dict], sort_alphabetically: bool = True) -> dict[str, dict[str, float]]:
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
    result = {
        user: {
            "assigned_story_points": round(assigned.get(user, 0.0), 2),
            "completed_story_points": round(completed.get(user, 0.0), 2),
        }
        for user in users
    }

    if not sort_alphabetically:
        result = dict(sorted(result.items(), key=lambda x: x[1].get("completed_story_points", 0)))

    return result


def performance_per_user(issues: list[dict], sort_alphabetically: bool = True) -> dict[str, dict[str, float]]:
    completed_story_points: dict[str, float] = defaultdict(float)
    cycle_days: dict[str, float] = defaultdict(float)
    completed_without_story_points: dict[str, int] = defaultdict(int)

    for issue in issues:
        if issue.get("status") != "closed":
            continue

        split = issue.get("cycle_time_days_by_user") or {}
        if not split:
            continue

        sp = issue.get("story_points")
        if sp is None:
            for user in split:
                completed_without_story_points[user] += 1
            continue

        per_user_sp = issue.get("story_points_by_cycle_user") or {}
        for user, share_days in split.items():
            cycle_days[user] += float(share_days)
            completed_story_points[user] += float(per_user_sp.get(user, 0.0))

    users = sorted(set(completed_story_points) | set(cycle_days) | set(completed_without_story_points))
    result: dict[str, dict[str, float]] = {}
    for user in users:
        total_sp = float(completed_story_points.get(user, 0.0))
        total_cycle = float(cycle_days.get(user, 0.0))
        result[user] = {
            "completed_story_points_for_performance": round(total_sp, 2),
            "total_cycle_time_days_for_performance": round(total_cycle, 2),
            "performance_sp_per_day": round(total_sp / total_cycle, 4) if total_cycle > 0 else 0.0,
            "completed_without_story_points": float(completed_without_story_points.get(user, 0)),
        }

    if not sort_alphabetically:
        result = dict(sorted(result.items(), key=lambda x: x[1].get("performance_sp_per_day", 0)))

    return result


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
                "status": "completed"
                if (closed_at - expected_close).total_seconds() < 0
                else "failed",
            }
        )

    return rows
