"""Google Forms test runner using direct HTTPS submissions.

The program reads public form metadata, creates random answers, and posts those
answers to the form's own ``formResponse`` endpoint.  The system's default browser
is opened once for visibility; no particular browser, browser clicks, or terminal
confirmation are required.
"""

from __future__ import annotations

import html
import http.cookiejar
import json
import os
import random
import string
import sys
import time
import urllib.error
import urllib.parse
import urllib.request
import webbrowser
from dataclasses import dataclass
from datetime import date, timedelta
from html.parser import HTMLParser
from pathlib import Path
from typing import Any, Iterable


MAX_RUNS = 50
FORM_HOSTS = {"docs.google.com", "forms.gle"}
USER_AGENT = "Mozilla/5.0 (compatible; GoogleFormTester/1.0)"


@dataclass(frozen=True)
class FormField:
    """A prefillable field discovered in a Google Form."""

    entry_id: str
    title: str
    question_type: int
    choices: tuple[str, ...] = ()


@dataclass(frozen=True)
class SubmissionDetails:
    """The endpoint and hidden values required by a Google Forms submission."""

    action: str
    hidden_fields: tuple[tuple[str, str], ...]


class _FormHTMLParser(HTMLParser):
    def __init__(self) -> None:
        super().__init__()
        self.form_action: str | None = None
        self.hidden_fields: list[tuple[str, str]] = []

    def handle_starttag(
        self, tag: str, attrs: list[tuple[str, str | None]]
    ) -> None:
        attributes = dict(attrs)
        if tag == "form" and "formResponse" in (attributes.get("action") or ""):
            self.form_action = attributes.get("action")
        elif (
            tag == "input"
            and attributes.get("type", "").lower() == "hidden"
            and attributes.get("name")
        ):
            self.hidden_fields.append(
                (attributes["name"] or "", attributes.get("value") or "")
            )


def looks_like_google_form_url(value: str) -> bool:
    """Return True when *value* resembles a Google Forms URL."""
    try:
        parsed = urllib.parse.urlparse(value.strip())
    except ValueError:
        return False
    host = (parsed.hostname or "").lower()
    if parsed.scheme not in {"http", "https"} or host not in FORM_HOSTS:
        return False
    if host == "forms.gle":
        return bool(parsed.path.strip("/"))
    return "/forms/" in parsed.path and bool(parsed.path.strip("/"))


def get_form_url() -> str:
    """Prompt until a plausible Google Forms URL is supplied."""
    while True:
        value = input("Enter Google Form URL: ").strip()
        if not value:
            print("[form-test] URL cannot be empty.")
        elif not looks_like_google_form_url(value):
            print("[form-test] Enter a docs.google.com/forms or forms.gle link.")
        else:
            return value


def get_run_count() -> int:
    """Prompt for a positive run count, capped at MAX_RUNS."""
    while True:
        value = input("How many test runs? ").strip()
        try:
            count = int(value)
        except ValueError:
            print(f"[form-test] Enter a whole number from 1 to {MAX_RUNS}.")
            continue
        if count < 1:
            print("[form-test] Run count must be at least 1.")
            continue
        if count > MAX_RUNS:
            print(f"[form-test] Capping the session at {MAX_RUNS} runs.")
            return MAX_RUNS
        return count


def _download_form(
    url: str, opener: urllib.request.OpenerDirector | None = None
) -> tuple[str, str]:
    request = urllib.request.Request(url, headers={"User-Agent": USER_AGENT})
    browser = opener or urllib.request.build_opener()
    with browser.open(request, timeout=15) as response:
        charset = response.headers.get_content_charset() or "utf-8"
        return response.read().decode(charset, errors="replace"), response.geturl()


def _submission_details(page: str, form_url: str) -> SubmissionDetails:
    parser = _FormHTMLParser()
    parser.feed(page)
    if parser.form_action:
        action = urllib.parse.urljoin(form_url, parser.form_action)
    else:
        parsed = urllib.parse.urlsplit(form_url)
        path = parsed.path.rstrip("/")
        if path.endswith("/viewform"):
            path = path[: -len("/viewform")] + "/formResponse"
        else:
            raise ValueError("form submission endpoint was not found")
        action = urllib.parse.urlunsplit((parsed.scheme, parsed.netloc, path, "", ""))
    return SubmissionDetails(action, tuple(parser.hidden_fields))


def _public_form_data(page: str) -> Any:
    marker = "FB_PUBLIC_LOAD_DATA_"
    marker_at = page.find(marker)
    if marker_at < 0:
        raise ValueError("public form metadata was not present")
    equals_at = page.find("=", marker_at + len(marker))
    if equals_at < 0:
        raise ValueError("public form metadata was incomplete")
    decoded_page = html.unescape(page)
    equals_at = decoded_page.find("=", decoded_page.find(marker) + len(marker))
    payload = decoded_page[equals_at + 1 :].lstrip()
    value, _ = json.JSONDecoder().raw_decode(payload)
    return value


def _walk(value: Any) -> Iterable[list[Any]]:
    if isinstance(value, list):
        yield value
        for child in value:
            yield from _walk(child)


def _choice_values(entry: list[Any]) -> tuple[str, ...]:
    """Extract direct Google Forms choice records from an entry definition."""
    if len(entry) < 2 or not isinstance(entry[1], list):
        return ()
    values: list[str] = []
    for item in entry[1]:
        if isinstance(item, list) and item and isinstance(item[0], str):
            candidate = item[0].strip()
            if candidate and candidate != "__other_option__":
                values.append(candidate)
    return tuple(dict.fromkeys(values))


def discover_form_fields(page: str) -> list[FormField]:
    """Discover standard question entries from Google's public page data."""
    data = _public_form_data(page)
    fields: list[FormField] = []
    seen: set[str] = set()

    for candidate in _walk(data):
        if (
            len(candidate) < 5
            or not isinstance(candidate[1], str)
            or not isinstance(candidate[3], int)
            or not isinstance(candidate[4], list)
        ):
            continue
        title = candidate[1].strip() or "Untitled question"
        question_type = candidate[3]
        for entry in candidate[4]:
            if not (isinstance(entry, list) and entry and isinstance(entry[0], int)):
                continue
            entry_id = f"entry.{entry[0]}"
            if entry_id in seen:
                continue
            seen.add(entry_id)
            fields.append(
                FormField(entry_id, title, question_type, _choice_values(entry))
            )
    return fields


def _random_text(title: str, run_number: int) -> str:
    lower = title.lower()
    suffix = "".join(random.choices(string.ascii_lowercase + string.digits, k=6))
    if "email" in lower:
        return f"form.test+run{run_number}.{suffix}@example.com"
    if any(word in lower for word in ("phone", "mobile", "telephone")):
        return "9" + "".join(random.choices(string.digits, k=9))
    if any(word in lower for word in ("age", "number", "quantity", "score")):
        return str(random.randint(1, 100))
    if "name" in lower:
        return f"Test User {run_number}-{suffix}"
    return f"QA test run {run_number} - {suffix}"


def generate_test_data(
    fields: list[FormField], run_number: int
) -> dict[str, list[str]]:
    """Create random, visibly synthetic answers for all discovered fields."""
    answers: dict[str, list[str]] = {}
    today = date.today()
    for field in fields:
        if field.choices:
            if field.question_type == 4:  # checkboxes
                amount = random.randint(1, min(2, len(field.choices)))
                answers[field.entry_id] = random.sample(list(field.choices), amount)
            else:
                answers[field.entry_id] = [random.choice(field.choices)]
        elif field.question_type == 9:  # date
            answers[field.entry_id] = [
                (today - timedelta(days=random.randint(0, 365))).isoformat()
            ]
        elif field.question_type == 10:  # time
            answers[field.entry_id] = [f"{random.randint(8, 18):02d}:{random.choice((0, 15, 30, 45)):02d}"]
        else:
            answers[field.entry_id] = [_random_text(field.title, run_number)]
    return answers


def _prefilled_url(url: str, answers: dict[str, list[str]]) -> str:
    parsed = urllib.parse.urlsplit(url)
    existing = [
        (key, value)
        for key, value in urllib.parse.parse_qsl(parsed.query, keep_blank_values=True)
        if not key.startswith("entry.")
    ]
    pairs = existing + [
        (entry_id, answer)
        for entry_id, values in answers.items()
        for answer in values
    ]
    return urllib.parse.urlunsplit(
        (parsed.scheme, parsed.netloc, parsed.path, urllib.parse.urlencode(pairs), "")
    )


def _opera_paths() -> Iterable[Path]:
    """Yield common Opera locations for the optional last-resort fallback."""
    roots = [
        os.environ.get("LOCALAPPDATA"),
        os.environ.get("PROGRAMFILES"),
        os.environ.get("PROGRAMFILES(X86)"),
    ]
    for root in filter(None, roots):
        yield Path(root) / "Programs" / "Opera" / "opera.exe"
        yield Path(root) / "Opera" / "launcher.exe"


def open_form(url: str) -> bool:
    """Open in the OS default browser; optionally fall back to Opera."""
    print("[form-test] Opening form in the system default browser...")
    try:
        if webbrowser.open(url, new=2, autoraise=True):
            return True
    except webbrowser.Error as exc:
        print(f"[form-test] Default browser could not be opened: {exc}")

    for path in _opera_paths():
        if path.is_file():
            try:
                print("[form-test] Trying the optional Opera fallback...")
                return webbrowser.BackgroundBrowser(str(path)).open(url, new=2)
            except (OSError, webbrowser.Error):
                continue
    return False


def print_run_summary(
    fields: list[FormField], answers: dict[str, list[str]]
) -> None:
    """Print the generated data so the tester can verify the prefill."""
    if not fields:
        print("[form-test] Auto-fill unavailable; complete this run manually.")
        return
    print(f"[form-test] Prepared {len(fields)} field(s):")
    for field in fields:
        print(f"  - {field.title}: {', '.join(answers[field.entry_id])}")


def submit_form(
    opener: urllib.request.OpenerDirector,
    details: SubmissionDetails,
    form_url: str,
    answers: dict[str, list[str]],
) -> None:
    """Submit one generated response, raising an exception on HTTP failure."""
    pairs = [
        (name, value)
        for name, value in details.hidden_fields
        if name and not name.startswith("entry.")
    ]
    pairs.extend(
        (entry_id, answer)
        for entry_id, values in answers.items()
        for answer in values
    )
    existing_names = {name for name, _ in pairs}
    for name, value in (("fvv", "1"), ("draftResponse", "[]"), ("pageHistory", "0")):
        if name not in existing_names:
            pairs.append((name, value))

    body = urllib.parse.urlencode(pairs).encode("utf-8")
    parsed_action = urllib.parse.urlsplit(details.action)
    request = urllib.request.Request(
        details.action,
        data=body,
        headers={
            "User-Agent": USER_AGENT,
            "Content-Type": "application/x-www-form-urlencoded",
            "Referer": form_url,
            "Origin": f"{parsed_action.scheme}://{parsed_action.netloc}",
        },
        method="POST",
    )
    with opener.open(request, timeout=20) as response:
        response.read()
        if response.status != 200:
            raise urllib.error.HTTPError(
                details.action,
                response.status,
                "Google Forms did not accept the response",
                response.headers,
                None,
            )


def run_session(form_url: str, run_count: int) -> None:
    """Generate and submit all requested test responses automatically."""
    print("[form-test] Starting session")
    opener = urllib.request.build_opener(
        urllib.request.HTTPCookieProcessor(http.cookiejar.CookieJar())
    )
    try:
        page, resolved_url = _download_form(form_url, opener)
        if not looks_like_google_form_url(resolved_url):
            raise ValueError("the link redirected outside Google Forms")
        fields = discover_form_fields(page)
        if not fields:
            raise ValueError("no automatically fillable fields were found")
        details = _submission_details(page, resolved_url)
    except (OSError, ValueError, json.JSONDecodeError, urllib.error.URLError) as exc:
        print(f"[form-test] Cannot start automatic submission: {exc}")
        return

    print(f"[form-test] Found {len(fields)} automatically fillable field(s).")
    if not open_form(resolved_url):
        print("[form-test] Browser launch was not confirmed; submissions will continue.")

    completed = 0
    while completed < run_count:
        run_number = completed + 1
        print(f"\n[form-test] Run {run_number}/{run_count}")
        answers = generate_test_data(fields, run_number)
        print_run_summary(fields, answers)
        print("[form-test] Submitting automatically...")
        for attempt in range(1, 4):
            try:
                submit_form(opener, details, resolved_url, answers)
                completed += 1
                print("[form-test] Run completed")
                break
            except (OSError, urllib.error.URLError) as exc:
                if attempt == 3:
                    print(f"[form-test] Submission failed after 3 attempts: {exc}")
                    print(f"[form-test] Session stopped ({completed}/{run_count} completed).")
                    return
                retry_delay = random.uniform(1, 3)
                print(
                    f"[form-test] Submission attempt {attempt} failed; "
                    f"retrying in {retry_delay:.1f} seconds..."
                )
                time.sleep(retry_delay)

        if completed < run_count:
            delay = random.uniform(1, 3)
            print(f"[form-test] Next run in {delay:.1f} seconds...")
            time.sleep(delay)

    print(f"[form-test] Session complete: {completed}/{run_count} runs.")


def main() -> int:
    try:
        form_url = get_form_url()
        run_count = get_run_count()
        run_session(form_url, run_count)
        return 0
    except (KeyboardInterrupt, EOFError):
        print("\n[form-test] Interrupted. Exiting cleanly.")
        return 130


if __name__ == "__main__":
    sys.exit(main())
