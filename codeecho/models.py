"""
Data models for the codeecho duplicate detection pipeline.

:author: Ron Webb
:since: 1.0.0
"""

from dataclasses import dataclass, field

BASELINE_FORMAT_VERSION = 1
CLONE_TYPES: tuple[int, ...] = (1, 2, 3)


@dataclass(slots=True)
class Fragment:  # pylint: disable=too-many-instance-attributes
    """Represents a code fragment (function, class, or file block) extracted from a source file."""

    fragment_id: str
    session_id: str
    file_path: str
    language: str
    fragment_type: str
    start_line: int
    end_line: int
    token_count: int = 0
    raw_hash: str | None = None
    normalized_hash: str | None = None
    token_sequence: list[str] = field(default_factory=list, repr=False)
    normalized_tokens: list[str] = field(default_factory=list, repr=False)
    source_text: str = ""


@dataclass
class CloneGroup:
    """Represents a cluster of code fragments that are clones of each other."""

    group_id: str
    session_id: str
    clone_type: int
    representative_hash: str | None = None
    similarity_score: float | None = None
    member_fragment_ids: list[str] = field(default_factory=list)


@dataclass
class ReportGroup:
    """
    One clone group selected for reporting.

    :author: Ron Webb
    :since: 2.0.0
    """

    group: CloneGroup
    members: list[Fragment]
    basis_internal: bool | None = None


@dataclass(frozen=True)
class ScanSettings:
    """The options that decide what counts as a clone.

    :author: Ron Webb
    :since: 2.0.0
    """

    types: tuple[int, ...]
    threshold: float
    min_tokens: int
    code_blocks_only: bool


@dataclass
class Baseline:
    """Finding counts per file key and clone type, with the settings that produced them.

    :author: Ron Webb
    :since: 2.0.0
    """

    settings: ScanSettings
    counts: dict[str, dict[int, int]]
    format_version: int = BASELINE_FORMAT_VERSION


@dataclass(frozen=True)
class SettingDifference:
    """A detection setting whose value differs from the one the baseline was written with.

    :author: Ron Webb
    :since: 2.0.0
    """

    setting: str
    baseline: object
    current: object

    @staticmethod
    def format_value(value: object) -> str:
        """Return *value* as shown to the user.

        :since: 2.0.0
        """
        return ",".join(map(str, value)) if isinstance(value, tuple) else str(value)

    def describe(self) -> str:
        """Return the difference as a sentence.

        :since: 2.0.0
        """
        return (
            f"{self.setting} differs from the baseline (baseline: {self.format_value(self.baseline)}, "
            f"this run: {self.format_value(self.current)})"
        )


@dataclass(frozen=True)
class BaselineOutcome:
    """What applying ``--baseline`` did to a run.

    :author: Ron Webb
    :since: 2.0.0
    """

    path: str
    hidden_count: int
    setting_differences: list[SettingDifference] = field(default_factory=list)


@dataclass
class ScanResult:  # pylint: disable=too-many-instance-attributes
    """Summary statistics for a completed duplicate detection scan."""

    session_id: str
    version: str
    scan_path: list[str]
    files_scanned: int
    fragments_extracted: int
    type1_groups: int
    type2_groups: int
    type3_groups: int
    basis_paths: list[str] = field(default_factory=list)
    basis_type1_groups: int = 0
    basis_type2_groups: int = 0
    basis_type3_groups: int = 0
    baseline: BaselineOutcome | None = None
