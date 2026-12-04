import subprocess
import sys

import pytest

from web_blocker import __version__
from web_blocker.cli import main


def test_version_flag_prints_name_and_version(capsys: pytest.CaptureFixture[str]) -> None:
    with pytest.raises(SystemExit) as exc:
        main(["--version"])
    assert exc.value.code == 0
    assert capsys.readouterr().out.strip() == f"web-blocker {__version__}"


def test_no_arguments_exits_zero() -> None:
    assert main([]) == 0


def test_module_entry_point_runs() -> None:
    result = subprocess.run(
        [sys.executable, "-m", "web_blocker", "--version"],
        capture_output=True,
        text=True,
        check=True,
    )
    assert result.stdout.strip() == f"web-blocker {__version__}"
