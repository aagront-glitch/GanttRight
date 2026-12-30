"""Microsoft Project binary (.mpp) importer with two-tier backend support.

Tier 1 (Full Project 98–365 coverage): Uses ``mpxj`` (via ``jpype1`` + local Java JRE)
to convert any MPP8/MPP9/MPP12/MPP14 file into MSPDI XML and passes it directly into
:func:`ganttcraft.io.xml_msp.import_msp_xml`.

Tier 2 (Built-in zero-dependency MPP14+ reader): Uses :mod:`ganttcraft.io.mpp14`
(pure Python stdlib — no Java, no Node.js, no ``olefile`` required) to decode
Project 2010–365 binary ``.mpp`` files directly into a GanttRight :class:`Project`.
"""

from __future__ import annotations

from dataclasses import dataclass
import importlib.util
from pathlib import Path
import shutil
import tempfile
from typing import Dict, Optional

from ..core.models import Project
from .mpp14 import (
    Mpp14Error,
    Mpp14PasswordError,
    Mpp14UnsupportedFormatError,
    import_mpp14_bytes,
)
from .xml_msp import import_msp_xml

OLE2_MAGIC = b"\xd0\xcf\x11\xe0\xa1\xb1\x1a\xe1"

MPP_STREAM_VERSIONS: Dict[bytes, str] = {
    b"   114": "MPP14 (Project 2010–365)",
    b"   112": "MPP12 (Project 2003–2007)",
    b"   19": "MPP9 (Project 2000–2002)",
    b"   18": "MPP8 (Project 98)",
}


class MppImportError(ValueError):
    """Raised when an .mpp file cannot be imported with the available backends."""


@dataclass
class MppBackendStatus:
    """Reports which .mpp parsing backends are available on the current machine."""

    mpxj_installed: bool
    jpype_installed: bool
    java_available: bool
    olefile_installed: bool
    builtin_mpp14_ready: bool = True

    @property
    def full_mpp_ready(self) -> bool:
        return self.mpxj_installed and self.jpype_installed and self.java_available

    def summary(self) -> str:
        if self.full_mpp_ready:
            return (
                "Full .mpp support ready (MPXJ + Java for Project 98–365, "
                "plus built-in MPP14+ reader for Project 2010–365)."
            )
        return (
            "Built-in MPP14+ reader ready (Project 2010–365, no Java or Node.js required). "
            "Optional: install MPXJ + Java JRE (pip install mpxj) for legacy Project 98–2007 .mpp files."
        )


def get_mpp_backend_status() -> MppBackendStatus:
    return MppBackendStatus(
        mpxj_installed=importlib.util.find_spec("mpxj") is not None,
        jpype_installed=importlib.util.find_spec("jpype") is not None,
        java_available=shutil.which("java") is not None,
        olefile_installed=importlib.util.find_spec("olefile") is not None,
        builtin_mpp14_ready=True,
    )


def detect_mpp_format(data: bytes) -> Optional[str]:
    """Identify whether raw bytes look like an OLE2 Microsoft Project .mpp file.

    Returns a human-readable version string (e.g. ``'MPP14 (Project 2010–365)'``),
    ``'OLE2 (Unknown MPP version)'`` for valid OLE2 files without recognized UTF-16LE
    version directory tags, or ``None`` if the data is not an OLE2 compound file.
    """
    if len(data) < len(OLE2_MAGIC) or data[: len(OLE2_MAGIC)] != OLE2_MAGIC:
        return None
    for marker, label in MPP_STREAM_VERSIONS.items():
        if marker in data or marker.decode("ascii").encode("utf-16le") in data:
            return label
    return "OLE2 (Unknown MPP version)"


def _convert_with_mpxj(path: Path) -> str:
    """Convert an .mpp file to MSPDI XML using mpxj + jpype1."""
    import jpype  # type: ignore[import-not-found]
    import mpxj  # type: ignore[import-not-found]  # noqa: F401

    if not jpype.isJVMStarted():
        jpype.startJVM(convertStrings=True)

    from org.mpxj.mspdi import MSPDIWriter  # type: ignore[import-not-found]
    from org.mpxj.reader import UniversalProjectReader  # type: ignore[import-not-found]

    reader = UniversalProjectReader()
    project_file = reader.read(str(path))
    if project_file is None:
        raise MppImportError(f"MPXJ could not read '{path.name}'.")

    with tempfile.NamedTemporaryFile(suffix=".xml", delete=False) as tmp:
        tmp_path = Path(tmp.name)
    try:
        MSPDIWriter().write(project_file, str(tmp_path))
        return tmp_path.read_text(encoding="utf-8", errors="replace")
    finally:
        if tmp_path.exists():
            tmp_path.unlink()


def _inspect_with_olefile(path: Path) -> tuple[str, bool]:
    """Return ``(format_label, has_task_stream)`` using pure-Python ``olefile``."""
    import olefile  # type: ignore[import-not-found]

    if not olefile.isOleFile(str(path)):
        raise MppImportError(f"'{path.name}' is not a valid binary .mpp (OLE2) file.")

    with olefile.OleFileIO(str(path)) as ole:
        dirs = ["/".join(entry) for entry in ole.listdir()]
        has_tasks = any("TBkndTask" in d for d in dirs)
        if any(d.startswith("   114") for d in dirs):
            return "MPP14 (Project 2010–365)", has_tasks
        if any(d.startswith("   112") for d in dirs):
            return "MPP12 (Project 2003–2007)", has_tasks
        if any(d.startswith("   19") for d in dirs):
            return "MPP9 (Project 2000–2002)", has_tasks
        if any(d.startswith("   18") for d in dirs):
            return "MPP8 (Project 98)", has_tasks
        return "OLE2 (Unknown MPP version)", has_tasks


def import_mpp_file(path: Path | str) -> Project:
    """Import a Microsoft Project binary ``.mpp`` file into a GanttRight :class:`Project`.

    Uses MPXJ (when ``mpxj`` + ``jpype1`` + Java are available) for complete Project 98–365
    conversion through the MSPDI 2007 XML importer, and otherwise decodes MPP14+
    (Project 2010–365) files natively via the built-in zero-dependency Python reader.
    """
    target = Path(path)
    if not target.exists():
        raise MppImportError(f"File not found: {target}")

    raw = target.read_bytes()
    detected = detect_mpp_format(raw)
    if detected is None:
        raise MppImportError(
            f"'{target.name}' is not a valid Microsoft Project .mpp (OLE2 compound) file."
        )

    status = get_mpp_backend_status()
    if status.full_mpp_ready:
        try:
            xml_text = _convert_with_mpxj(target)
        except MppImportError:
            raise
        except Exception as exc:
            raise MppImportError(f"MPXJ failed to import '{target.name}': {exc}") from exc
        project = import_msp_xml(xml_text)
        if not project.title or project.title == "Imported Project":
            project.title = target.stem
        return project

    # Tier 2: built-in pure-Python MPP14+ reader (no Java / Node.js / olefile required)
    native_error: Optional[str] = None
    try:
        return import_mpp14_bytes(raw, fallback_title=target.stem)
    except Mpp14PasswordError as exc:
        raise MppImportError(str(exc)) from exc
    except Mpp14UnsupportedFormatError as exc:
        native_error = str(exc)
    except Mpp14Error as exc:
        native_error = str(exc)

    if status.olefile_installed:
        try:
            detected, has_tasks = _inspect_with_olefile(target)
            if not has_tasks:
                raise MppImportError(
                    f"Detected {detected} in '{target.name}', but no task table was found "
                    "(the file may be password-protected, encrypted, or corrupted). "
                    "Export it as MS Project XML (.xml) or install MPXJ + Java to inspect further."
                )
        except MppImportError:
            raise
        except Exception:
            pass

    missing = []
    if not status.mpxj_installed or not status.jpype_installed:
        missing.append("pip install mpxj")
    if not status.java_available:
        missing.append("Java JRE (e.g. sudo apt install default-jre-headless)")
    fix_hint = " and ".join(missing) or "pip install mpxj"
    detail = f" ({native_error})" if native_error else ""
    if "MPP14" in detected:
        raise MppImportError(
            f"Could not decode {detected} in '{target.name}' with the built-in reader{detail}. "
            f"You can export it as MS Project XML (.xml) or install MPXJ ({fix_hint})."
        )
    raise MppImportError(
        f"Detected {detected} in '{target.name}'. The built-in reader supports MPP14+ "
        f"(Project 2010–365) natively; older Project 98–2007 .mpp files require MPXJ ({fix_hint}) "
        "or exporting as MS Project XML (.xml)."
    )
