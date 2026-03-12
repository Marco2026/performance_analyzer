from datetime import datetime, timezone

import requests


def _parse_iso(date_str: str) -> datetime:
    return datetime.fromisoformat(date_str.replace("Z", "+00:00"))


def _to_aware(dt: datetime | None) -> datetime | None:
    if dt is None:
        return None
    return dt if dt.tzinfo else dt.replace(tzinfo=timezone.utc)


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
            if "pull_request" in issue:
                continue

            closed_at = _parse_iso(issue["closed_at"])
            if start_date and closed_at < start_date:
                continue
            if end_date and closed_at > end_date:
                continue

            created_at = _parse_iso(issue["created_at"])
            duration_start = max(created_at, start_date) if start_date else created_at
            duration_days = (closed_at - duration_start).total_seconds() / 86400

            result.append(
                {
                    "number": issue["number"],
                    "title": issue["title"],
                    "assignees": [user["login"] for user in issue["assignees"]],
                    "created_at": created_at,
                    "closed_at": closed_at,
                    "duration_days": duration_days,
                    "status": "closed",
                }
            )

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
            if "pull_request" in issue:
                continue

            created_at = _parse_iso(issue["created_at"])
            if created_at > reference:
                continue

            duration_start = max(created_at, start_date) if start_date else created_at
            duration_days = (reference - duration_start).total_seconds() / 86400

            result.append(
                {
                    "number": issue["number"],
                    "title": issue["title"],
                    "assignees": [user["login"] for user in issue["assignees"]],
                    "created_at": created_at,
                    "closed_at": None,
                    "duration_days": duration_days,
                    "status": "open",
                }
            )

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
