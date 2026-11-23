"""One entry point for the usual commands (the old commands keep working; this only calls them).

python -I -X utf8 tools/kmm.py build          # build everything, write build/, no install   (tools/build/kmm_build.py --write all)
python -I -X utf8 tools/kmm.py check          # offline checks                                (tools/verify_all.py)
python -I -X utf8 tools/kmm.py install        # build once, check its output, install         (kmm_build.py --write all --install)
                                              # refuses while kenshi_x64.exe runs
python -I -X utf8 tools/kmm.py report [...]   # after a play session -> logs/session_last.txt (tools/session_report.py)
python -I -X utf8 tools/kmm.py save [name]    # what is really worn in a save, newest by default (tools/save_report.py)
python -I -X utf8 tools/kmm.py state          # rewrite the generated part of docs/state.md (tools/state_md.py)
Extra arguments after the subcommand are passed to the tool.
"""
import os
import subprocess
import sys

TOOLS = os.path.dirname(os.path.abspath(__file__))
COMMANDS = {
    "build": (os.path.join("build", "kmm_build.py"), ["--write", "all"]),
    "check": ("verify_all.py", []),
    "install": (os.path.join("build", "kmm_build.py"), ["--write", "all", "--install"]),
    "report": ("session_report.py", []),
    "save": ("save_report.py", []),
    "state": ("state_md.py", []),
}


def game_running():
    try:
        out = subprocess.run(["tasklist", "/FI", "IMAGENAME eq kenshi_x64.exe"], capture_output=True, text=True).stdout
    except OSError:
        return False
    return "kenshi_x64.exe" in out.lower()


def main(argv):
    if not argv or argv[0] not in COMMANDS:
        print(__doc__)
        return 2
    cmd, rest = argv[0], argv[1:]
    if cmd == "install" and game_running():
        print("kmm install: kenshi_x64.exe is running; install only with the game closed")
        return 1
    script, fixed = COMMANDS[cmd]
    return subprocess.run([sys.executable, "-I", "-X", "utf8", os.path.join(TOOLS, script)] + fixed + rest).returncode


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
