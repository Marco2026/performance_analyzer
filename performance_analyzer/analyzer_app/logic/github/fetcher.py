from datetime import datetime, timezone
import re

import requests

_SP_PATTERN = re.compile(r"^sp\s*:\s*(\d+(?:\.\d+)?)$", re.IGNORECASE)
_GITHUB_API_VERSION = "2022-11-28"


def _parse_iso(date_str: str) -> datetime:
    return datetime.fromisoformat(date_str.replace("Z", "+00:00"))


def _to_aware(dt: datetime | None) -> datetime | None:
    if dt is None:
        return None
    return dt if dt.tzinfo else dt.replace(tzinfo=timezone.utc)


def _extract_story_points(labels: list[dict]) -> float | None:
    for label in labels:
        name = str(label.get("name") or "").strip()
        match = _SP_PATTERN.match(name)
        if not match:
            continue
        return float(match.group(1))
    return None


def _github_headers(token: str, include_timeline_preview: bool = False) -> dict[str, str]:
    accept = "application/vnd.github+json"
    if include_timeline_preview:
        # Keep the classic projects preview for timeline payload compatibility.
        accept = f"{accept}, application/vnd.github.starfox-preview+json"
    return {
        "Authorization": f"Bearer {token}",
        "Accept": accept,
        "X-GitHub-Api-Version": _GITHUB_API_VERSION,
    }


def _paginate_issues(token: str, owner: str, repo: str, state: str) -> list[dict]:
    headers = _github_headers(token)
    page = 1
    all_issues: list[dict] = []
    while True:
        url = f"https://api.github.com/repos/{owner}/{repo}/issues?state={state}&per_page=100&page={page}"
        response = requests.get(url, headers=headers, timeout=30)
        response.raise_for_status()
        payload = response.json()
        if not payload:
            break
        all_issues.extend(payload)
        page += 1
    return all_issues


def _fetch_issue_timeline(token: str, owner: str, repo: str, issue_number: int) -> list[dict]:
    headers = _github_headers(token, include_timeline_preview=True)
    page = 1
    all_events: list[dict] = []
    while True:
        url = (
            f"https://api.github.com/repos/{owner}/{repo}/issues/{issue_number}/timeline"
            f"?per_page=100&page={page}"
        )
        response = requests.get(url, headers=headers, timeout=30)
        response.raise_for_status()
        payload = response.json()
        if not payload:
            break
        all_events.extend(payload)
        page += 1
    return all_events


def _compute_cycle_time_split(issue: dict, timeline_events: list[dict]) -> dict[str, float]:
    closed_at = issue.get("closed_at")
    if not closed_at:
        return {}

    final_assignees = {str(user).strip() for user in (issue.get("assignees") or []) if str(user).strip()}
    if not final_assignees:
        return {}

    tracked_events: list[tuple[datetime, str, str]] = []
    for event in timeline_events:
        event_type = str(event.get("event") or "")
        if event_type not in {"assigned", "unassigned"}:
            continue
        assignee = event.get("assignee") or {}
        login = str(assignee.get("login") or "").strip()
        if not login or login not in final_assignees:
            continue

        created_raw = event.get("created_at")
        if not created_raw:
            continue
        created_at = _parse_iso(created_raw)
        if created_at > closed_at:
            continue
        tracked_events.append((created_at, event_type, login))

    tracked_events.sort(key=lambda item: item[0])
    if not tracked_events:
        return {}

    splits: dict[str, float] = {}
    active_assignees: set[str] = set()
    cursor = tracked_events[0][0]

    for event_time, event_type, login in tracked_events:
        delta_days = (event_time - cursor).total_seconds() / 86400
        if delta_days > 0 and active_assignees:
            share = delta_days / len(active_assignees)
            for user in active_assignees:
                splits[user] = splits.get(user, 0.0) + share

        if event_type == "assigned":
            active_assignees.add(login)
        elif event_type == "unassigned":
            active_assignees.discard(login)

        cursor = event_time

    tail_days = (closed_at - cursor).total_seconds() / 86400
    if tail_days > 0 and active_assignees:
        share = tail_days / len(active_assignees)
        for user in active_assignees:
            splits[user] = splits.get(user, 0.0) + share

    return {user: value for user, value in splits.items() if value > 0 and user in final_assignees}


def _build_story_points_split(story_points: float | None, cycle_split: dict[str, float]) -> dict[str, float]:
    if story_points is None or not cycle_split:
        return {}
    total_cycle = sum(cycle_split.values())
    if total_cycle <= 0:
        return {}
    return {
        user: float(story_points) * (cycle_days / total_cycle)
        for user, cycle_days in cycle_split.items()
    }


def _normalize_issue(issue: dict, now: datetime | None = None) -> dict | None:
    if "pull_request" in issue:
        return None

    created_at = _parse_iso(issue["created_at"])
    closed_at_raw = issue.get("closed_at")
    closed_at = _parse_iso(closed_at_raw) if closed_at_raw else None
    status = "closed" if closed_at else "open"
    end_dt = closed_at or (now or datetime.now(tz=timezone.utc))
    lead_time_days = (end_dt - created_at).total_seconds() / 86400

    labels = issue.get("labels") or []
    return {
        "number": issue["number"],
        "title": issue["title"],
        "assignees": [user["login"] for user in issue["assignees"]],
        "labels": [str(label.get("name") or "") for label in labels],
        "story_points": _extract_story_points(labels),
        "created_at": created_at,
        "closed_at": closed_at,
        "lead_time_days": lead_time_days,
        "status": status,
        "cycle_time_days": 0.0,
        "cycle_time_days_by_user": {},
        "story_points_by_cycle_user": {},
    }


def fetch_closed_issues(
    token: str,
    owner: str,
    repo: str,
    start_date: datetime | None = None,
    end_date: datetime | None = None,
) -> list[dict]:
    start_date = _to_aware(start_date)
    end_date = _to_aware(end_date)
    result = []
    timeline_cache: dict[int, list[dict]] = {}

    for issue in _paginate_issues(token, owner, repo, state="closed"):
        normalized = _normalize_issue(issue)
        if not normalized or not normalized["closed_at"]:
            continue

        closed_at = normalized["closed_at"]
        if start_date and closed_at < start_date:
            continue
        if end_date and closed_at > end_date:
            continue

        created_at = normalized["created_at"]
        lead_start = max(created_at, start_date) if start_date else created_at
        normalized["lead_time_days"] = (closed_at - lead_start).total_seconds() / 86400

        issue_number = int(normalized["number"])
        timeline = timeline_cache.get(issue_number)
        if timeline is None:
            timeline = _fetch_issue_timeline(token, owner, repo, issue_number)
            timeline_cache[issue_number] = timeline

        cycle_split = _compute_cycle_time_split(normalized, timeline)

        normalized["cycle_time_days_by_user"] = {
            user: round(value, 4) for user, value in cycle_split.items() if value > 0
        }
        normalized["cycle_time_days"] = round(sum(cycle_split.values()), 4)
        normalized["story_points_by_cycle_user"] = {
            user: round(value, 4)
            for user, value in _build_story_points_split(normalized.get("story_points"), cycle_split).items()
            if value > 0
        }
        result.append(normalized)

    return result


def fetch_open_issues(
    token: str,
    owner: str,
    repo: str,
    start_date: datetime | None = None,
    end_date: datetime | None = None,
) -> list[dict]:
    start_date = _to_aware(start_date)
    end_date = _to_aware(end_date)
    now = datetime.now(tz=timezone.utc)
    reference = min(end_date, now) if end_date else now

    result = []
    for issue in _paginate_issues(token, owner, repo, state="open"):
        normalized = _normalize_issue(issue, now=reference)
        if not normalized or normalized["status"] != "open":
            continue

        created_at = normalized["created_at"]
        if created_at > reference:
            continue

        lead_start = max(created_at, start_date) if start_date else created_at
        normalized["lead_time_days"] = (reference - lead_start).total_seconds() / 86400
        result.append(normalized)

    return result


def fetch_all_issues(
    token: str,
    owner: str,
    repo: str,
    start_date: datetime | None = None,
    end_date: datetime | None = None,
) -> list[dict]:
    return fetch_closed_issues(token, owner, repo, start_date, end_date) + fetch_open_issues(
        token,
        owner,
        repo,
        start_date,
        end_date,
    )


def fetch_issue_by_id(token: str, owner: str, repo: str, issue_id: int) -> dict | None:
    headers = _github_headers(token)
    url = f"https://api.github.com/repos/{owner}/{repo}/issues/{issue_id}"
    response = requests.get(url, headers=headers, timeout=30)
    if response.status_code == 404:
        return None
    response.raise_for_status()
    return _normalize_issue(response.json())
