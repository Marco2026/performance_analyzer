from collections import defaultdict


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
