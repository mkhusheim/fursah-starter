"""Check that no file under app/ reads the computer's clock.

Run:  python -m pytest checks/test_clock.py

"Today" is fixed: 18 October 2026, 12:00 in Riyadh. Use `deps.now` inside a
request and `CLASSROOM_NOW` (app/clock.py) in scripts. The check reads your
source code; it does not run it.
"""
import ast
from pathlib import Path

import pytest

APP = Path(__file__).resolve().parents[1] / "app"
FORBIDDEN = {
    "datetime.datetime.now", "datetime.datetime.utcnow", "datetime.datetime.today",
    "datetime.date.today", "time.time", "time.time_ns",
}
# Read the clock only when called without the time to format or convert.
CLOCK_WHEN_NO_TIME = {"time.localtime": 0, "time.gmtime": 0, "time.ctime": 0, "time.asctime": 0, "time.strftime": 1}


def clock_reads(source: str) -> list[tuple[int, str]]:
    """(line, name) of every use of a clock function, however it was imported."""
    tree = ast.parse(source)
    imported: dict[str, str] = {}
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            for item in node.names:
                imported[(item.asname or item.name).split(".")[0]] = item.name if item.asname else item.name.split(".")[0]
        elif isinstance(node, ast.ImportFrom) and node.module:
            for item in node.names:
                imported[item.asname or item.name] = f"{node.module}.{item.name}"

    shadowed: list[set[str]] = []

    def dotted(node):
        parts = []
        while isinstance(node, ast.Attribute):
            parts.append(node.attr)
            node = node.value
        if not isinstance(node, ast.Name) or node.id not in imported or any(node.id in names for names in shadowed):
            return None
        return ".".join([imported[node.id], *reversed(parts)])

    def local_names(func) -> set[str]:
        args = func.args
        names = {a.arg for a in [*args.posonlyargs, *args.args, *args.kwonlyargs]}
        names |= {a.arg for a in (args.vararg, args.kwarg) if a}
        for inner in ast.walk(func):
            if isinstance(inner, ast.Name) and isinstance(inner.ctx, ast.Store):
                names.add(inner.id)
        return names

    found = []

    def visit(node):
        is_function = isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef, ast.Lambda))
        if is_function:
            shadowed.append(local_names(node))
        if isinstance(node, (ast.Attribute, ast.Name)) and dotted(node) in FORBIDDEN:
            found.append((node.lineno, dotted(node)))
        elif isinstance(node, ast.Call):
            name = dotted(node.func)
            if name in CLOCK_WHEN_NO_TIME:
                given = len(node.args) + len([k for k in node.keywords if k.arg in (None, "secs", "t", "time_tuple")])
                none_given = any(isinstance(a, ast.Constant) and a.value is None for a in node.args[CLOCK_WHEN_NO_TIME[name]:])
                if given <= CLOCK_WHEN_NO_TIME[name] or (given == CLOCK_WHEN_NO_TIME[name] + 1 and none_given):
                    found.append((node.lineno, name + "()"))
        for child in ast.iter_child_nodes(node):
            visit(child)
        if is_function:
            shadowed.pop()

    visit(tree)
    return found


def source_files() -> list[Path]:
    return sorted(p for p in APP.rglob("*.py") if p != APP / "clock.py" and "__pycache__" not in p.parts)


def test_there_are_source_files_to_scan():
    assert source_files()


def test_only_app_clock_py_is_exempt():
    assert APP / "clock.py" not in source_files()
    assert all(p.name != "clock.py" or p.parent != APP for p in source_files())
    nested = APP / "agents" / "clock.py"
    assert nested.exists() is False or nested in source_files()


@pytest.mark.parametrize("path", source_files(), ids=lambda p: str(p.relative_to(APP)))
def test_no_file_reads_the_computers_clock(path):
    found = [f"{path.relative_to(APP.parent)}:{line}  {name}" for line, name in clock_reads(path.read_text(encoding="utf-8"))]
    assert not found, (
        "These lines read the computer's clock:\n  " + "\n  ".join(found)
        + "\nUse `deps.now` inside a request, or CLASSROOM_NOW from app/clock.py in a script."
    )


@pytest.mark.parametrize("source", [
    "import datetime\ndatetime.datetime.now()",
    "from datetime import datetime\ndatetime.now()",
    "from datetime import datetime as dt\ndt.utcnow()",
    "from datetime import date\ndate.today()",
    "import datetime as d\nd.date.today()",
    "import time\ntime.time()",
    "import time as t\nt.time_ns()",
    "from time import time\ntime()",
    "import time\ntime.strftime('%Y-%m-%d')",
    "import time\ntime.localtime()",
    "import time\ntime.gmtime()",
    "import time\ntime.ctime()",
    "import time\ntime.asctime()",
    "import time as t\nt.strftime('%H')",
    "from time import strftime\nstrftime('%Y')",
    "from time import localtime as lt\nlt()",
    "import datetime as dt\ndt.datetime.now()",
    "from datetime import datetime as D\nD.now()",
    "from datetime import datetime as D\nx = D.now",
    "from dataclasses import field\nfrom datetime import datetime\nx = field(default_factory=datetime.now)",
    "import time\ndef f(t):\n    return time.time()",
])
def test_the_scan_catches_every_way_to_read_the_clock(source):
    assert clock_reads(source)


@pytest.mark.parametrize("source", [
    "from datetime import datetime\ndatetime.fromisoformat('2026-10-18T12:00:00+03:00')",
    "import time\ntime.perf_counter()",
    "import time\ntime.strftime('%Y', time.gmtime(0))",
    "import time\ntime.ctime(0)",
    "import time\ntime.localtime(1_000_000)",
    "from app.clock import CLASSROOM_NOW\nCLASSROOM_NOW.date()",
    "import time\nfrom datetime import datetime\ndef year(time: datetime):\n    return time.strftime('%Y')",
])
def test_the_scan_leaves_other_code_alone(source):
    assert not clock_reads(source)
