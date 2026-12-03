"""Stage 8: Transparent Python-based submission readiness scoring."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Iterable


@dataclass
class ReadinessScoreBreakdown:
    readiness_score: int
    error_count: int
    warning_count: int
    info_count: int
    passed_count: int
    recommended_actions: list[str]


def calculate_readiness_score(issues: Iterable[object]) -> ReadinessScoreBreakdown:
    """Calculate transparent 0-100 readiness score deterministically in Python.

    Scoring logic:
    - Starts at 100
    - Each unresolved ERROR deducts 18 points (max impact scales naturally; floors at 0)
    - Each unresolved WARNING deducts 7 points
    - Each unresolved INFO item deducts 2 points
    - Resolved / accepted-fix issues restore their penalty (dismissed warnings/info restore full penalty;
      dismissed errors restore half unless resolved/accepted)
    - If there are 0 checks at all, score is 0.
    """
    issue_list = list(issues)
    if not issue_list:
        return ReadinessScoreBreakdown(
            readiness_score=0,
            error_count=0,
            warning_count=0,
            info_count=0,
            passed_count=0,
            recommended_actions=["Upload documents and run analysis to compute submission readiness."],
        )

    total_errors = 0
    total_warnings = 0
    total_info = 0
    total_passed = 0

    penalty = 0
    unresolved_error_titles: list[str] = []
    unresolved_warning_titles: list[str] = []

    for item in issue_list:
        sev = getattr(item, "severity", "INFO")
        status = getattr(item, "review_status", "unresolved")
        title = getattr(item, "title", "Issue")

        if sev == "ERROR":
            total_errors += 1
            if status == "unresolved":
                penalty += 18
                unresolved_error_titles.append(title)
            elif status == "dismissed":
                penalty += 6
        elif sev == "WARNING":
            total_warnings += 1
            if status == "unresolved":
                penalty += 7
                unresolved_warning_titles.append(title)
        elif sev == "INFO":
            total_info += 1
            if status == "unresolved":
                penalty += 2
        elif sev == "SUCCESS":
            total_passed += 1

    score = max(0, min(100, 100 - penalty))

    actions: list[str] = []
    if unresolved_error_titles:
        actions.append(
            f"Resolve {len(unresolved_error_titles)} critical error(s) first (starting with: {unresolved_error_titles[0]})."
        )
    if unresolved_warning_titles:
        actions.append(
            f"Verify {len(unresolved_warning_titles)} warning(s) across your documents (e.g., {unresolved_warning_titles[0]})."
        )
    if not unresolved_error_titles and not unresolved_warning_titles:
        actions.append(
            "All critical errors and warnings are addressed. Complete your final checklist and download the report before submitting."
        )

    return ReadinessScoreBreakdown(
        readiness_score=score,
        error_count=total_errors,
        warning_count=total_warnings,
        info_count=total_info,
        passed_count=total_passed,
        recommended_actions=actions,
    )
