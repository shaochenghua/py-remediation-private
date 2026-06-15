"""Restore archive deposition files by copying a prior .V* version to the next version.

When a remediation step writes a bad file to archive (e.g. model V18), this utility
rolls forward from the last good version (e.g. V17) by appending it as the next
version (e.g. V19). wwPDB archive convention is to append versions; bad versions
are left in place.

Uses ``remediation.utils.mmcif.mmcifHandling`` and the same PathInfo /
``copy_output_to_next_*`` pattern as production remediation scripts.

Run on OneDep::

    python remediation/utils/restore_archive_from_previous.py \\
        -e D_1000223683

    python remediation/utils/restore_archive_from_previous.py \\
        --entry-list entries.txt --restore_to_archive

    python remediation/utils/restore_archive_from_previous.py \\
        --entry-list entries.txt \\
        --summary-csv project_entry_summary.csv \\
        --include-from-summary \\
        --restore_to_archive
"""

from __future__ import annotations

import argparse
import os
import re
from pathlib import Path

import pandas as pd
from wwpdb.apps.wf_engine.engine.WFEapplications import killAllWF

from remediation.utils.mmcif import mmcifHandling

ARCHIVE_COPY_OK_RE = re.compile(r"^OK\s*\(\d+\):\s*(.+)$", re.M)
ENTRY_ID_RE = re.compile(r"D_\d+")
DEFAULT_UPDATED_STATUS = "updated"
DEFAULT_WORKFLOW_KILLER = "ArchiveRestoreKiller"

FILE_TYPE_CONFIG = {
    "model": {
        "summary_col": "mmcif_status",
        "get_latest": "get_latest_model",
        "get_next": "get_next_model",
        "copy_method": "copy_output_to_next_model",
        "path_method": "getModelPdbxFilePath",
        "path_kwargs": {},
    },
    "str": {
        "summary_col": "str_status",
        "get_latest": "get_latest_str",
        "get_next": "get_next_str",
        "copy_method": "copy_output_to_next_str",
        "path_method": "getNMRCombinedFilePath",
        "path_kwargs": {"formatType": "pdbx"},
    },
    "cs": {
        "summary_col": "cs_status",
        "get_latest": "get_latest_cs",
        "get_next": "get_next_cs",
        "copy_method": "copy_output_to_next_cs",
        "path_method": "getChemcialShiftsFilePath",
        "path_kwargs": {"formatType": "pdbx"},
    },
    "mr": {
        "summary_col": "mr_status",
        "get_latest": "get_latest_mr",
        "get_next": "get_next_mr",
        "copy_method": "copy_output_to_next_mr",
        "path_method": "getMolecularRestraintsFilePath",
        "path_kwargs": {"formatType": "mr"},
    },
}


def parse_archive_copy_log(text: str) -> list[str]:
    """Extract deposition IDs from an archive copy summary ``OK (N): ...`` line."""

    match = ARCHIVE_COPY_OK_RE.search(text)
    if not match:
        return []
    return sorted(set(ENTRY_ID_RE.findall(match.group(1))))


def load_entry_ids_from_file(path: str | Path) -> list[str]:
    """Load deposition IDs from a text file (one per line, ``#`` comments allowed)."""

    return [
        line.strip()
        for line in Path(path).read_text(encoding="utf-8").splitlines()
        if line.strip() and not line.strip().startswith("#")
    ]


def load_entry_ids(
    *,
    single_entry: str | None = None,
    entry_list_path: str | Path | None = None,
    archive_copy_log_path: str | Path | None = None,
) -> list[str]:
    """Resolve the deposition ID list from CLI-style inputs."""

    if single_entry:
        return [single_entry.strip()]

    if archive_copy_log_path:
        text = Path(archive_copy_log_path).read_text(encoding="utf-8", errors="replace")
        ids_from_log = parse_archive_copy_log(text)
        if not ids_from_log:
            raise ValueError(
                f"No OK (...) entry list found in {archive_copy_log_path}"
            )
        return ids_from_log

    if not entry_list_path:
        raise ValueError("Provide single_entry, entry_list_path, or archive_copy_log_path")

    path = Path(entry_list_path)
    if not path.is_file():
        raise FileNotFoundError(f"Entry list not found: {path}")
    return load_entry_ids_from_file(path)


def load_summary_csv(summary_csv: str | Path | None) -> pd.DataFrame:
    if not summary_csv:
        return pd.DataFrame()
    path = Path(summary_csv)
    if not path.is_file():
        return pd.DataFrame()
    return pd.read_csv(path)


def file_types_for_entry(
    entry_id: str,
    *,
    include_from_summary: bool = False,
    explicit_file_types: list[str] | None = None,
    summary_df: pd.DataFrame | None = None,
    summary_entry_col: str = "entry_id",
    summary_updated_status: str = DEFAULT_UPDATED_STATUS,
) -> list[str]:
    """Choose which archive file types to restore for one deposition."""

    file_types = ["model"]
    if not include_from_summary and not explicit_file_types:
        return file_types

    if explicit_file_types:
        return explicit_file_types

    summary_df = summary_df if summary_df is not None else pd.DataFrame()
    if summary_df.empty or entry_id not in summary_df[summary_entry_col].values:
        return file_types

    row = summary_df.loc[summary_df[summary_entry_col] == entry_id].iloc[0]
    for file_type, cfg in FILE_TYPE_CONFIG.items():
        if file_type == "model":
            continue
        if row[cfg["summary_col"]] == summary_updated_status:
            file_types.append(file_type)
    return file_types


def version_from_path(path_info, file_path: str | None) -> int | None:
    if not file_path:
        return None
    _dep_id, _content, _fmt, _part, version = path_info.splitFileName(
        os.path.basename(file_path)
    )
    return version


def get_file_at_version(ch: mmcifHandling, file_type: str, version_id: int | str) -> str | None:
    cfg = FILE_TYPE_CONFIG[file_type]
    path_method = getattr(ch.pathInfo, cfg["path_method"])
    return path_method(
        dataSetId=ch.depid,
        fileSource=ch.fileSource,
        versionId=str(version_id),
        mileStone=ch.mileStone,
        **cfg["path_kwargs"],
    )


def restore_file_type(
    ch: mmcifHandling,
    file_type: str,
    versions_back: int = 1,
    *,
    apply: bool = False,
) -> dict:
    """Plan or apply restore for one file type on an open mmcifHandling instance."""

    cfg = FILE_TYPE_CONFIG[file_type]
    latest_path = getattr(ch, cfg["get_latest"])()
    if not latest_path or not os.path.isfile(latest_path):
        return _result_row(
            file_type=file_type,
            status="missing_latest",
            latest_path=latest_path or "",
            message=f"{file_type} latest not found",
        )

    latest_version = version_from_path(ch.pathInfo, latest_path)
    if latest_version is None:
        return _result_row(
            file_type=file_type,
            status="bad_latest_name",
            latest_path=latest_path,
            message=f"could not parse latest {file_type} version",
        )

    source_version = latest_version - versions_back
    if source_version < 1:
        return _result_row(
            file_type=file_type,
            status="no_source_version",
            latest_path=latest_path,
            message=(
                f"{file_type} latest V{latest_version}; "
                f"cannot go back {versions_back} version(s)"
            ),
        )

    source_path = get_file_at_version(ch, file_type, source_version)
    if not source_path or not os.path.isfile(source_path):
        return _result_row(
            file_type=file_type,
            status="missing_source",
            latest_path=latest_path,
            source_path=source_path or "",
            message=f"{file_type} source V{source_version} not found",
        )

    dest_path = getattr(ch, cfg["get_next"])()
    dest_version = version_from_path(ch.pathInfo, dest_path)

    if not apply:
        return _result_row(
            file_type=file_type,
            status="planned",
            latest_path=latest_path,
            source_path=source_path,
            dest_path=dest_path,
            message=(
                f"would copy {file_type} V{source_version} -> V{dest_version} "
                f"(latest V{latest_version} unchanged)"
            ),
        )

    ch.set_output_mmcif(output_path=source_path)
    copied = getattr(ch, cfg["copy_method"])()
    if copied:
        return _result_row(
            file_type=file_type,
            status="ok",
            latest_path=latest_path,
            source_path=source_path,
            dest_path=dest_path,
            message=f"copied {file_type} V{source_version} -> V{dest_version}",
        )

    return _result_row(
        file_type=file_type,
        status="copy_failed",
        latest_path=latest_path,
        source_path=source_path,
        dest_path=dest_path,
        message=f"{cfg['copy_method']} returned False",
    )


def restore_entry(
    entry_id: str,
    file_types: list[str] | None = None,
    *,
    versions_back: int = 1,
    apply: bool = False,
    workflow_killer: str = DEFAULT_WORKFLOW_KILLER,
) -> list[dict]:
    """Restore one or more archive file types for a deposition ID."""

    file_types = file_types or ["model"]
    ch = mmcifHandling(depID=entry_id)
    rows: list[dict] = []
    try:
        if apply:
            kill_status = killAllWF(entry_id, workflow_killer)
            if kill_status != "OK":
                for file_type in file_types:
                    rows.append(
                        {
                            "entry_id": entry_id,
                            "file_type": file_type,
                            "status": "workflow_kill_failed",
                            "latest_path": "",
                            "source_path": "",
                            "dest_path": "",
                            "message": str(kill_status),
                        }
                    )
                return rows

        for file_type in file_types:
            row = restore_file_type(
                ch, file_type, versions_back=versions_back, apply=apply
            )
            row["entry_id"] = entry_id
            rows.append(row)
        return rows
    finally:
        ch.remove_working_path()


def restore_entries(
    entry_ids: list[str],
    *,
    file_types: list[str] | None = None,
    include_from_summary: bool = False,
    summary_df: pd.DataFrame | None = None,
    summary_entry_col: str = "entry_id",
    summary_updated_status: str = DEFAULT_UPDATED_STATUS,
    versions_back: int = 1,
    apply: bool = False,
    workflow_killer: str = DEFAULT_WORKFLOW_KILLER,
) -> list[dict]:
    """Restore archive files for many deposition IDs."""

    result_rows: list[dict] = []
    summary_df = summary_df if summary_df is not None else pd.DataFrame()

    for entry_id in entry_ids:
        entry_file_types = file_types
        if entry_file_types is None:
            entry_file_types = file_types_for_entry(
                entry_id,
                include_from_summary=include_from_summary,
                explicit_file_types=None,
                summary_df=summary_df,
                summary_entry_col=summary_entry_col,
                summary_updated_status=summary_updated_status,
            )

        result_rows.extend(
            restore_entry(
                entry_id,
                entry_file_types,
                versions_back=versions_back,
                apply=apply,
                workflow_killer=workflow_killer,
            )
        )
    return result_rows


def print_summary(result_rows: list[dict], *, apply: bool = False) -> None:
    by_entry: dict[str, list[dict]] = {}
    for row in result_rows:
        by_entry.setdefault(row["entry_id"], []).append(row)

    ok_entries = []
    failed_entries = []
    for entry_id, rows in sorted(by_entry.items()):
        if all(r["status"] in ("ok", "planned") for r in rows):
            ok_entries.append(entry_id)
        else:
            failed_entries.append((entry_id, rows))

    label = "Archive restore summary" if apply else "Archive restore dry-run summary"
    print(f"\n=== {label} ===")
    ok_label = "OK" if apply else "would restore"
    print(f"{ok_label} ({len(ok_entries)}): {', '.join(ok_entries) or 'none'}")

    auxiliary = sorted(
        {
            entry_id
            for entry_id, rows in by_entry.items()
            if any(
                r["file_type"] != "model" and r["status"] in ("ok", "planned")
                for r in rows
            )
        }
    )
    if auxiliary:
        print(f"Auxiliary file restores ({len(auxiliary)}): {', '.join(auxiliary)}")

    if failed_entries:
        print(f"FAILED ({len(failed_entries)}):")
        for entry_id, rows in failed_entries:
            print(f"  {entry_id}:")
            for row in rows:
                if row["status"] not in ("ok", "planned"):
                    print(f"    - {row['file_type']}: {row['message']}")


def write_summary_csv(result_rows: list[dict], output_path: str | Path) -> None:
    path = Path(output_path)
    path.parent.mkdir(parents=True, exist_ok=True)
    pd.DataFrame(result_rows).to_csv(path, index=False)


def build_arg_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        description=(
            "Restore archive files by copying a previous .V* file to the next "
            "version (standard wwPDB append; does not delete the bad version)."
        )
    )
    parser.add_argument("-e", "--entry", help="Single deposition ID")
    parser.add_argument("--entry-list", help="Text file with one deposition ID per line")
    parser.add_argument(
        "--from-archive-copy-log",
        help="File containing an 'OK (N): D_..., ...' archive copy summary line",
    )
    parser.add_argument(
        "--summary-csv",
        help="Project entry summary CSV (used with --include-from-summary)",
    )
    parser.add_argument(
        "--summary-entry-col",
        default="entry_id",
        help="Entry ID column in summary CSV (default: entry_id)",
    )
    parser.add_argument(
        "--summary-updated-status",
        default=DEFAULT_UPDATED_STATUS,
        help=f"Status value meaning 'was updated' (default: {DEFAULT_UPDATED_STATUS})",
    )
    parser.add_argument(
        "--include-from-summary",
        action="store_true",
        help=(
            "Also restore STR/CS/MR when the summary CSV marks them as updated "
            "(requires --summary-csv; model is always restored)"
        ),
    )
    parser.add_argument(
        "--file-types",
        help="Comma-separated file types for all entries (model,str,cs,mr)",
    )
    parser.add_argument(
        "--versions-back",
        type=int,
        default=1,
        help="Copy latest minus N to next version (default: 1)",
    )
    parser.add_argument(
        "--workflow-killer",
        default=DEFAULT_WORKFLOW_KILLER,
        help=f"Workflow killer name passed to killAllWF (default: {DEFAULT_WORKFLOW_KILLER})",
    )
    parser.add_argument(
        "--output-summary",
        help="Write per-file restore results to this CSV path",
    )
    parser.add_argument(
        "--restore_to_archive",
        action="store_true",
        help="Kill workflows and copy previous files to next archive versions",
    )
    return parser


def run_from_args(args: argparse.Namespace) -> list[dict]:
    if args.versions_back < 1:
        raise SystemExit("--versions-back must be >= 1")

    if args.include_from_summary and not args.summary_csv:
        raise SystemExit("--include-from-summary requires --summary-csv")

    explicit_file_types = None
    if args.file_types:
        explicit_file_types = [
            ft.strip() for ft in args.file_types.split(",") if ft.strip()
        ]
        unknown = set(explicit_file_types) - set(FILE_TYPE_CONFIG)
        if unknown:
            raise SystemExit(f"Unknown file types: {', '.join(sorted(unknown))}")

    if not args.entry and not args.entry_list and not args.from_archive_copy_log:
        raise SystemExit("Provide -e/--entry, --entry-list, or --from-archive-copy-log")

    try:
        entry_ids = load_entry_ids(
            single_entry=args.entry,
            entry_list_path=args.entry_list,
            archive_copy_log_path=args.from_archive_copy_log,
        )
    except (FileNotFoundError, ValueError) as exc:
        raise SystemExit(str(exc)) from exc

    summary_df = load_summary_csv(args.summary_csv)

    mode = "RESTORE" if args.restore_to_archive else "DRY RUN"
    print(f"{mode} — {len(entry_ids)} entries, versions_back={args.versions_back}")
    if args.include_from_summary:
        print(
            f"Including auxiliary restores where {args.summary_entry_col} "
            f"columns mark status={args.summary_updated_status!r}."
        )
    if not args.restore_to_archive:
        print("Pass --restore_to_archive to apply changes on OneDep.")

    result_rows = restore_entries(
        entry_ids,
        file_types=explicit_file_types,
        include_from_summary=args.include_from_summary,
        summary_df=summary_df,
        summary_entry_col=args.summary_entry_col,
        summary_updated_status=args.summary_updated_status,
        versions_back=args.versions_back,
        apply=args.restore_to_archive,
        workflow_killer=args.workflow_killer,
    )

    for entry_id in entry_ids:
        entry_rows = [row for row in result_rows if row["entry_id"] == entry_id]
        file_types = sorted({row["file_type"] for row in entry_rows})
        show_detail = len(entry_ids) <= 20 or any(
            r["status"] not in ("ok", "planned") for r in entry_rows
        )
        if show_detail:
            extra = [ft for ft in file_types if ft != "model"]
            suffix = f" (+{','.join(extra)})" if extra else ""
            print(f"{entry_id}{suffix}:")
            for row in entry_rows:
                print(f"  {row['file_type']}: {row['status']} — {row['message']}")

    print_summary(result_rows, apply=args.restore_to_archive)

    if args.output_summary:
        write_summary_csv(result_rows, args.output_summary)
        print(f"\nWrote summary to {args.output_summary}")

    return result_rows


def main(argv: list[str] | None = None) -> None:
    parser = build_arg_parser()
    args = parser.parse_args(argv)
    run_from_args(args)


def _result_row(
    *,
    file_type: str,
    status: str,
    latest_path: str = "",
    source_path: str = "",
    dest_path: str = "",
    message: str = "",
) -> dict:
    return {
        "file_type": file_type,
        "status": status,
        "latest_path": latest_path,
        "source_path": source_path,
        "dest_path": dest_path,
        "message": message,
    }


if __name__ == "__main__":
    main()
