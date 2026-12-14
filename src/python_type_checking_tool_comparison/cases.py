"""Load the comparison cases in `cases/`.

Each case is a Python file whose module docstring describes it. A trailing
comment marks each line to report on:

- `# reveal: <label>` on a `reveal_type(...)` line records the revealed type.
- `# probe: <label>` on any line records the errors and warnings there.
"""

import ast
import re
from dataclasses import dataclass
from pathlib import Path
from typing import Literal

_MARKER = re.compile(r"#\s*(?P<kind>reveal|probe):\s*(?P<label>.+?)\s*$")


@dataclass(frozen=True)
class Marker:
    line: int
    kind: Literal["reveal", "probe"]
    label: str


@dataclass(frozen=True)
class Case:
    id: str
    path: Path
    title: str
    description: str
    source: str
    markers: tuple[Marker, ...]


def parse_case(case_id: str, path: Path, source: str) -> Case:
    """Parse one case file. `path` is relative to the repository root."""
    docstring = ast.get_docstring(ast.parse(source))
    if not docstring:
        raise ValueError(f"{path}: a case needs a module docstring")
    title, _, rest = docstring.partition("\n")
    description = " ".join(rest.split())
    markers: list[Marker] = []
    labels: set[str] = set()
    for number, text in enumerate(source.splitlines(), start=1):
        match = _MARKER.search(text)
        if match is None:
            continue
        label = match["label"]
        if label in labels:
            raise ValueError(f"{path}:{number}: duplicate marker label {label!r}")
        labels.add(label)
        kind: Literal["reveal", "probe"] = "reveal" if match["kind"] == "reveal" else "probe"
        markers.append(Marker(number, kind, label))
    return Case(case_id, path, title.strip(), description, source, tuple(markers))


def load_cases(directory: Path, root: Path) -> list[Case]:
    """Load every `*.py` case in `directory`, sorted by file name."""
    return [
        parse_case(file.stem, file.relative_to(root), file.read_text(encoding="utf-8"))
        for file in sorted(directory.glob("*.py"))
    ]
