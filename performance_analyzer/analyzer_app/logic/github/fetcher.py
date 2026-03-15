from datetime import datetime, timezone
import re

import requests

_SP_PATTERN = re.compile(r"^sp\s*:\s*(\d+(?:\.\d+)?)$", re.IGNORECASE)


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


def _normalize_issue(issue: dict, now: datetime | None = None) -> dict | None:
    if "pull_request" in issue:
        return None

    created_at = _parse_iso(issue["created_at"])
    closed_at_raw = issue.get("closed_at")
    closed_at = _parse_iso(closed_at_raw) if closed_at_raw else None
    status = "closed" if closed_at else "open"
    end_dt = closed_at or (now or datetime.now(tz=timezone.utc))
    duration_days = (end_dt - created_at).total_seconds() / 86400

    labels = issue.get("labels") or []
    return {
        "number": issue["number"],
        "title": issue["title"],
        "assignees": [user["login"] for user in issue["assignees"]],
        "labels": [str(label.get("name") or "") for label in labels],
        "story_points": _extract_story_points(labels),
        "created_at": created_at,
        "closed_at": closed_at,
        "duration_days": duration_days,
        "status": status,
    }


def fetch_closed_issues(
    token: str,
    owner: str,
    repo: str,
    start_date: datetime | None = None,
    end_date: datetime | None = None,
) -> list[dict]:
    headers = {"Authorization": f"token {token}"}
    url = f"https://api.github.com/repos/{owner}/{repo}/issues?state=closed&per_page=100"

    start_date = _to_aware(start_date)
    end_date = _to_aware(end_date)
    result = []

    while url:
        response = requests.get(url, headers=headers, timeout=30)
        response.raise_for_status()

        for issue in response.json():
            normalized = _normalize_issue(issue)
            if not normalized or not normalized["closed_at"]:
                continue

            closed_at = normalized["closed_at"]
            if start_date and closed_at < start_date:
                continue
            if end_date and closed_at > end_date:
                continue

            created_at = normalized["created_at"]
            duration_start = max(created_at, start_date) if start_date else created_at
            normalized["duration_days"] = (closed_at - duration_start).total_seconds() / 86400
            result.append(normalized)

        url = response.links.get("next", {}).get("url")

    return result


def fetch_open_issues(
    token: str,
    owner: str,
    repo: str,
    start_date: datetime | None = None,
    end_date: datetime | None = None,
) -> list[dict]:
    headers = {"Authorization": f"token {token}"}
    url = f"https://api.github.com/repos/{owner}/{repo}/issues?state=open&per_page=100"

    start_date = _to_aware(start_date)
    end_date = _to_aware(end_date)
    now = datetime.now(tz=timezone.utc)
    reference = min(end_date, now) if end_date else now

    result = []

    while url:
        response = requests.get(url, headers=headers, timeout=30)
        response.raise_for_status()

        for issue in response.json():
            normalized = _normalize_issue(issue, now=reference)
            if not normalized or normalized["status"] != "open":
                continue

            created_at = normalized["created_at"]
            if created_at > reference:
                continue

            duration_start = max(created_at, start_date) if start_date else created_at
            normalized["duration_days"] = (reference - duration_start).total_seconds() / 86400
            result.append(normalized)

        url = response.links.get("next", {}).get("url")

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
    headers = {"Authorization": f"token {token}"}
    url = f"https://api.github.com/repos/{owner}/{repo}/issues/{issue_id}"
    response = requests.get(url, headers=headers, timeout=30)
    if response.status_code == 404:
        return None
    response.raise_for_status()
    return _normalize_issue(response.json())
