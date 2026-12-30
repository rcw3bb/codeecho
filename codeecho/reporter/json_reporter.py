"""
JSON reporter: serialises clone detection results from the session database to a JSON file.

:author: Ron Webb
:since: 1.0.0
"""

import json
from dataclasses import asdict
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from logenrich import setup_logger

from ..models import BaselineOutcome, Fragment, ReportGroup, ScanResult

_logger = setup_logger("codeecho.reporter.json")


def _fragment_to_dict(
    frag: Fragment, basis_files: frozenset[str] | None
) -> dict[str, Any]:
    result: dict[str, Any] = {
        "fragment_id": frag.fragment_id,
        "file": frag.file_path,
        "language": frag.language,
        "fragment_type": frag.fragment_type,
        "start_line": frag.start_line,
        "end_line": frag.end_line,
        "token_count": frag.token_count,
        "source_text": frag.source_text,
    }
    if basis_files is not None:
        result["is_basis"] = frag.file_path in basis_files
    return result


def _group_to_dict(
    finding: ReportGroup, basis_files: frozenset[str] | None
) -> dict[str, Any]:
    group = finding.group
    result: dict[str, Any] = {
        "group_id": group.group_id,
        "clone_type": group.clone_type,
        "representative_hash": group.representative_hash,
        "members": [_fragment_to_dict(f, basis_files) for f in finding.members],
    }
    if group.similarity_score is not None:
        result["similarity_score"] = round(group.similarity_score, 4)
    if finding.basis_internal is not None:
        result["basis_internal"] = finding.basis_internal
    return result


def _baseline_to_dict(outcome: BaselineOutcome | None) -> dict[str, Any]:
    if outcome is None:
        return {"applied": False}
    return {
        "applied": True,
        "file": outcome.path,
        "hidden_groups": outcome.hidden_count,
        "setting_differences": [
            asdict(difference) for difference in outcome.setting_differences
        ],
    }


def write(
    result: ScanResult,
    findings: list[ReportGroup],
    output_path: Path,
    basis_files: frozenset[str] | None = None,
) -> Path:
    """Serialise *findings* to *output_path*.

    When *basis_files* is given, each member gains an ``is_basis`` flag, each group
    gains a ``basis_internal`` flag (True when every member is a basis file), and the
    summary gains per-type basis group counts (``basis_type1_groups``, etc.).

    :param result: Summary statistics from the scan.
    :param findings: Clone groups to report, already selected by the caller.
    :param output_path: Destination JSON file path.
    :param basis_files: Resolved ``--basis`` file paths, or ``None`` when unused.
    :returns: The resolved path of the written file.
    :since: 1.0.0
    """
    payload: dict[str, Any] = {
        "generated_at": datetime.now(timezone.utc).isoformat(),
        "version": result.version,
        "session_id": result.session_id,
        "scan_path": result.scan_path,
        "summary": {
            "files_scanned": result.files_scanned,
            "fragments_extracted": result.fragments_extracted,
            "type1_groups": result.type1_groups,
            "type2_groups": result.type2_groups,
            "type3_groups": result.type3_groups,
        },
        "clone_groups": [_group_to_dict(finding, basis_files) for finding in findings],
        "baseline": _baseline_to_dict(result.baseline),
    }
    if result.basis_paths:
        payload["basis_paths"] = result.basis_paths
        payload["summary"]["basis_type1_groups"] = result.basis_type1_groups
        payload["summary"]["basis_type2_groups"] = result.basis_type2_groups
        payload["summary"]["basis_type3_groups"] = result.basis_type3_groups

    output_path.parent.mkdir(parents=True, exist_ok=True)
    output_path.write_text(
        json.dumps(payload, indent=2, ensure_ascii=False), encoding="utf-8"
    )
    _logger.debug("JSON report written to %s", output_path)
    return output_path.resolve()
