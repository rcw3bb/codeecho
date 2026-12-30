"""
Selection and counting of the clone groups a run reports.

:author: Ron Webb
:since: 2.0.0
"""

from . import basis as basis_module
from .db import SessionDB
from .models import CLONE_TYPES, CloneGroup, Fragment, ReportGroup


def load_findings(
    session_db: SessionDB, session_id: str, basis_files: frozenset[str] | None
) -> list[ReportGroup]:
    """Read the clone groups of *session_id* and select the ones to report.

    :since: 2.0.0
    """
    groups = session_db.get_clone_groups(session_id)
    return select_findings(
        [(g, session_db.get_fragments_for_group(g)) for g in groups], basis_files
    )


def select_findings(
    groups_with_members: list[tuple[CloneGroup, list[Fragment]]],
    basis_files: frozenset[str] | None,
) -> list[ReportGroup]:
    """Return the groups to report, keeping only basis-touching ones when *basis_files* is given.

    :since: 2.0.0
    """
    if basis_files is None:
        return [ReportGroup(group, members) for group, members in groups_with_members]
    return [
        ReportGroup(group, members, basis_internal)
        for group, members, basis_internal in basis_module.filter_groups_for_basis(
            groups_with_members, basis_files
        )
    ]


def count_by_file_and_type(findings: list[ReportGroup]) -> dict[str, dict[int, int]]:
    """Count, per file path and clone type, the groups with at least one member in the file.

    :since: 2.0.0
    """
    counts: dict[str, dict[int, int]] = {}
    for finding in findings:
        for file_path in {member.file_path for member in finding.members}:
            by_type = counts.setdefault(file_path, {})
            by_type[finding.group.clone_type] = (
                by_type.get(finding.group.clone_type, 0) + 1
            )
    return counts


def count_by_type(findings: list[ReportGroup]) -> dict[int, int]:
    """Count *findings* per clone type.

    :since: 2.0.0
    """
    counts = dict.fromkeys(CLONE_TYPES, 0)
    for finding in findings:
        counts[finding.group.clone_type] += 1
    return counts
