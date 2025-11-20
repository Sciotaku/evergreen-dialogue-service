from __future__ import annotations

import asyncio
from dataclasses import asdict, dataclass
from datetime import datetime, timezone
import logging
import re
from typing import Any, Dict, Iterable, List, Optional, Sequence
from urllib.parse import urlencode

import httpx
from bs4 import BeautifulSoup


logger = logging.getLogger(__name__)


class CanvasApiError(RuntimeError):
    """Raised when a Canvas API call fails."""


@dataclass(slots=True)
class CanvasCourseSummary:
    id: int
    name: str
    course_code: Optional[str]
    term_name: Optional[str]
    syllabus_text: Optional[str]

    def to_dict(self) -> Dict[str, Any]:
        return asdict(self)


@dataclass(slots=True)
class CanvasAssignmentSummary:
    id: int
    name: Optional[str]
    description_text: Optional[str]
    due_at: Optional[str]
    points_possible: Optional[float]
    course_id: Optional[int]
    html_url: Optional[str]
    published: Optional[bool]
    workflow_state: Optional[str]
    submission_types: Optional[Sequence[str]]
    is_quiz_assignment: Optional[bool]
    unlock_at: Optional[str]
    lock_at: Optional[str]
    is_muted: bool
    submission_status: Optional[str]
    submission_grade: Optional[str]
    submission_score: Optional[float]
    submitted_at: Optional[str]

    def to_dict(self) -> Dict[str, Any]:
        payload = asdict(self)
        if payload.get("submission_types") is not None:
            payload["submission_types"] = list(payload["submission_types"])
        return payload


def _html_to_text(html: str) -> str:
    """Convert Canvas HTML payloads into readable plain text."""
    soup = BeautifulSoup(html, "html.parser")

    # Preserve anchor hrefs inline.
    for anchor in soup.find_all("a"):
        text = anchor.get_text(strip=True)
        href = anchor.get("href")
        if href and href != text:
            anchor.replace_with(f"{text} ({href})")
        else:
            anchor.replace_with(text)

    # Drop scripts/styles
    for tag in soup(["script", "style"]):
        tag.decompose()

    return soup.get_text(separator="\n", strip=True)


def _parse_canvas_datetime(value: Optional[str]) -> Optional[datetime]:
    if not value:
        return None

    try:
        normalized = value.replace("Z", "+00:00")
        return datetime.fromisoformat(normalized)
    except ValueError:
        logger.debug("Unable to parse Canvas datetime '%s'", value)
        return None


class CanvasClient:
    def __init__(
        self,
        *,
        access_token: str,
        instance_url: str,
        http_client: httpx.AsyncClient,
    ) -> None:
        self._access_token = access_token
        self._instance_url = instance_url.rstrip("/")
        self._api_base_url = f"{self._instance_url}/api/v1"
        self._http = http_client

    async def get_self_profile(self) -> Dict[str, Any]:
        return await self._get("/users/self/profile")

    async def get_courses(self) -> List[CanvasCourseSummary]:
        params: List[tuple[str, Any]] = [
            ("enrollment_state", "active"),
            ("per_page", 100),
            ("include[]", "syllabus_body"),
            ("include[]", "term"),
        ]
        raw_courses = await self._get("/courses", params=params)

        now = datetime.now(timezone.utc)
        processed: List[CanvasCourseSummary] = []

        for course in raw_courses:
            term_info = course.get("term") or {}
            start_at = _parse_canvas_datetime(term_info.get("start_at"))
            end_at = _parse_canvas_datetime(term_info.get("end_at"))
            if not start_at or not end_at:
                continue
            if not (start_at <= now <= end_at):
                continue

            syllabus_text = None
            if course.get("syllabus_body"):
                try:
                    syllabus_text = _html_to_text(course["syllabus_body"])
                except Exception:  # noqa: BLE001
                    logger.exception(
                        "Failed converting syllabus HTML to text for Canvas course %s",
                        course.get("id"),
                    )
                    syllabus_text = "[Error processing syllabus]"

            processed.append(
                CanvasCourseSummary(
                    id=course["id"],
                    name=course.get("name"),
                    course_code=course.get("course_code"),
                    term_name=term_info.get("name"),
                    syllabus_text=syllabus_text,
                )
            )

        return processed

    async def get_calendar_events(
        self,
        *,
        start_date: Optional[str] = None,
        end_date: Optional[str] = None,
        context_codes: Optional[Iterable[str]] = None,
    ) -> List[Dict[str, Any]]:
        params: List[tuple[str, Any]] = [("type", "event"), ("per_page", 100)]
        if start_date:
            params.append(("start_date", start_date))
        if end_date:
            params.append(("end_date", end_date))

        if context_codes:
            for code in context_codes:
                params.append(("context_codes[]", code))
        else:
            courses = await self.get_courses()
            profile = await self.get_self_profile()
            canvas_user_id = profile.get("id")
            codes = [f"course_{course.id}" for course in courses]
            if canvas_user_id:
                codes.insert(0, f"user_{canvas_user_id}")

            for code in codes:
                params.append(("context_codes[]", code))

        return await self._get("/calendar_events", params=params)

    async def get_assignments(self, course_ids: Sequence[int]) -> List[CanvasAssignmentSummary]:
        if not course_ids:
            return []

        query_params = [
            ("order_by", "due_at"),
            ("per_page", 100),
            ("include[]", "submission"),
        ]

        async def fetch_for_course(course_id: int) -> List[Dict[str, Any]]:
            try:
                return await self._get(
                    f"/courses/{course_id}/assignments",
                    params=query_params,
                )
            except CanvasApiError:
                logger.exception("Failed to fetch assignments for Canvas course %s", course_id)
                return []

        tasks = [asyncio.create_task(fetch_for_course(course_id)) for course_id in course_ids]
        raw_results = await asyncio.gather(*tasks)

        assignments: List[CanvasAssignmentSummary] = []
        for course_assignments in raw_results:
            for assignment in course_assignments:
                description_text: Optional[str] = None
                raw_description = assignment.get("description")
                if raw_description:
                    try:
                        description_text = _html_to_text(raw_description)
                    except Exception:  # noqa: BLE001
                        logger.exception(
                            "Failed converting assignment description for Canvas assignment %s",
                            assignment.get("id"),
                        )
                        description_text = "[Error processing description]"

                    if description_text:
                        description_text = await self._append_file_contents(
                            description_text, assignment_id=assignment.get("id")
                        )

                assignments.append(
                    CanvasAssignmentSummary(
                        id=assignment["id"],
                        name=assignment.get("name"),
                        description_text=description_text,
                        due_at=assignment.get("due_at"),
                        points_possible=assignment.get("points_possible"),
                        course_id=assignment.get("course_id"),
                        html_url=assignment.get("html_url"),
                        published=assignment.get("published"),
                        workflow_state=assignment.get("workflow_state"),
                        submission_types=assignment.get("submission_types"),
                        is_quiz_assignment=assignment.get("is_quiz_assignment"),
                        unlock_at=assignment.get("unlock_at"),
                        lock_at=assignment.get("lock_at"),
                        is_muted=bool(assignment.get("muted", False)),
                        submission_status=assignment.get("submission", {}).get("workflow_state"),
                        submission_grade=assignment.get("submission", {}).get("grade"),
                        submission_score=assignment.get("submission", {}).get("score"),
                        submitted_at=assignment.get("submission", {}).get("submitted_at"),
                    )
                )

        return assignments

    async def _append_file_contents(
        self,
        description_text: str,
        *,
        assignment_id: Optional[int],
    ) -> str:
        escaped_url = re.escape(self._instance_url)
        pattern = re.compile(
            rf"{escaped_url}(?:/courses/\d+)?/files/(\d+)(?:\?[^\s]*)?",
            re.IGNORECASE,
        )
        file_ids = {match.group(1) for match in pattern.finditer(description_text)}
        if not file_ids:
            return description_text

        file_contents: List[str] = []
        for file_id in file_ids:
            try:
                file_contents.append(await self._get_file_content_by_id(file_id))
            except CanvasApiError:
                logger.exception(
                    "Failed retrieving Canvas file %s linked in assignment %s",
                    file_id,
                    assignment_id,
                )
                file_contents.append(f"[Error retrieving content for linked file ID {file_id}]")

        if file_contents:
            contents = "\n\n--- Attached File Contents ---\n" + "\n\n---\n".join(file_contents)
            return f"{description_text}\n{contents}"

        return description_text

    async def _get_file_content_by_id(self, file_id: str) -> str:
        metadata = await self._get(f"/files/{file_id}")
        download_url = metadata.get("url")
        if not download_url:
            return f"[Could not retrieve download URL for file: {metadata.get('display_name', file_id)}]"

        headers = self._default_headers()

        response = await self._http.get(download_url, headers=headers)
        try:
            response.raise_for_status()
        except httpx.HTTPStatusError as exc:
            raise CanvasApiError(f"Failed to download Canvas file {file_id}") from exc

        content_type = response.headers.get("content-type", "")
        if content_type.startswith("text/plain"):
            return response.text
        if content_type.startswith("text/html"):
            return _html_to_text(response.text)
        if content_type.startswith("application/pdf"):
            return f"[PDF file: {metadata.get('display_name', file_id)} - text extraction not enabled]"

        return f"[Unsupported file type {content_type} for {metadata.get('display_name', file_id)}]"

    async def _get(
        self,
        endpoint: str,
        *,
        params: Optional[Iterable[tuple[str, Any]]] = None,
    ) -> Any:
        url = f"{self._api_base_url}{endpoint}"
        headers = self._default_headers()

        # We build params manually to preserve duplicate keys (e.g., include[]).
        query = None
        if params:
            query = urlencode(list(params), doseq=True)

        response = await self._http.get(url, headers=headers, params=query)

        try:
            response.raise_for_status()
        except httpx.HTTPStatusError as exc:
            payload = exc.response.text
            logger.error("Canvas API request failed for %s: %s", url, payload)
            raise CanvasApiError(f"Canvas API request failed for {endpoint}") from exc

        return response.json()

    def _default_headers(self) -> Dict[str, str]:
        return {
            "Authorization": f"Bearer {self._access_token}",
        }

