"""Offline tests for install safety in tools/build/kmm_build.py."""
import os
import sys

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))
sys.path.insert(0, os.path.join(ROOT, "tools", "build"))
from unittest import mock

import kmm_build


def test_running_game_is_refused_before_git_checks():
    processes = (
        "Image Name                     PID Session Name        Session#    Mem Usage\n"
        "KEnShI_X64.ExE                 123 Console                    1     10,000 K\n"
    )
    with mock.patch.object(kmm_build._subprocess, "check_output", return_value=processes) as run:
        try:
            kmm_build.check_install_safety()
        except SystemExit as exc:
            assert "kenshi_x64.exe is running" in str(exc)
        else:
            raise AssertionError("running game was not refused")
        assert run.call_count == 1


def test_linked_worktree_is_refused():
    with mock.patch.object(
        kmm_build._subprocess, "check_output",
        side_effect=[
            "Image Name                     PID Session Name        Session#    Mem Usage\n",
            ".git/worktrees/job-guard\n", ".git\n",
        ],
    ) as run:
        try:
            kmm_build.check_install_safety()
        except SystemExit as exc:
            assert "linked Git worktree" in str(exc)
        else:
            raise AssertionError("linked worktree was not refused")
        assert run.call_count == 3


def test_main_checkout_without_game_is_allowed():
    with mock.patch.object(
        kmm_build._subprocess, "check_output",
        side_effect=[
            "Image Name                     PID Session Name        Session#    Mem Usage\n",
            ".git\n", ".git\n",
        ],
    ) as run:
        try:
            kmm_build.check_install_safety()
        except SystemExit as exc:
            raise AssertionError("safe checkout was refused: " + str(exc))
        assert run.call_count == 3


if __name__ == "__main__":
    test_running_game_is_refused_before_git_checks()
    test_linked_worktree_is_refused()
    test_main_checkout_without_game_is_allowed()
    print("ALL OK")
