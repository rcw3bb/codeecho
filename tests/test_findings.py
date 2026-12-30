"""
Tests for codeecho.findings.

:author: Ron Webb
:since: 2.0.0
"""

from codeecho.findings import count_by_file_and_type, count_by_type, select_findings
from codeecho.models import CloneGroup, Fragment


def _group(
    group_id: str, clone_type: int, *file_paths: str
) -> tuple[CloneGroup, list[Fragment]]:
    members = [
        Fragment(
            fragment_id=f"{group_id}-{index}",
            session_id="s",
            file_path=file_path,
            language="Python",
            fragment_type="function",
            start_line=1,
            end_line=12,
        )
        for index, file_path in enumerate(file_paths)
    ]
    return CloneGroup(group_id=group_id, session_id="s", clone_type=clone_type), members


def test_select_findings_without_basis_returns_every_group():
    groups = [_group("g1", 1, "/a.py", "/b.py"), _group("g2", 2, "/c.py", "/d.py")]
    findings = select_findings(groups, None)
    assert [f.group.group_id for f in findings] == ["g1", "g2"]
    assert all(f.basis_internal is None for f in findings)


def test_select_findings_with_basis_keeps_touching_groups_and_flags_internal():
    groups = [
        _group("g1", 1, "/a.py", "/b.py"),
        _group("g2", 2, "/a.py", "/a.py"),
        _group("g3", 3, "/c.py", "/d.py"),
    ]
    findings = select_findings(groups, frozenset({"/a.py"}))
    assert [(f.group.group_id, f.basis_internal) for f in findings] == [
        ("g1", False),
        ("g2", True),
    ]


def test_count_by_file_and_type_counts_a_group_once_per_distinct_file():
    findings = select_findings(
        [
            _group("g1", 1, "/a.py", "/a.py", "/b.py"),
            _group("g2", 1, "/a.py", "/c.py"),
            _group("g3", 2, "/a.py"),
        ],
        None,
    )
    assert count_by_file_and_type(findings) == {
        "/a.py": {1: 2, 2: 1},
        "/b.py": {1: 1},
        "/c.py": {1: 1},
    }


def test_count_by_type_counts_groups_per_clone_type():
    findings = select_findings(
        [_group("g1", 1, "/a.py"), _group("g2", 3, "/b.py")], None
    )
    assert count_by_type(findings) == {1: 1, 2: 0, 3: 1}
