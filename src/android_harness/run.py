"""The android-harness CLI: exec Python from stdin with helpers pre-imported."""

import sys
from pathlib import Path

USAGE = """Usage:
  android-harness <<'PY'
  print(screen_info())
  PY

Commands:
  android-harness --doctor    diagnose ADB, device connection, and capture state
  android-harness skill       print the android-harness skill text
"""


def main():
    args = sys.argv[1:]
    if args and args[0] in {"-h", "--help"}:
        print(USAGE)
        return
    if args and args[0] in {"--doctor", "doctor"}:
        from .admin import run_doctor
        sys.exit(run_doctor())
    if args and args[0] == "skill":
        repo_root = Path(__file__).resolve().parent.parent.parent
        skill_file = repo_root / "SKILL.md"
        if skill_file.exists():
            print(skill_file.read_text(encoding="utf-8"), end="")
        else:
            print("SKILL.md not found.")
        return
    if args or sys.stdin.isatty():
        sys.exit(USAGE)

    code = sys.stdin.read()
    if not code.strip():
        sys.exit(USAGE)

    from . import helpers
    g = {k: v for k, v in vars(helpers).items() if not k.startswith("_")}
    g["__name__"] = "__main__"
    exec(code, g)


if __name__ == "__main__":
    main()
