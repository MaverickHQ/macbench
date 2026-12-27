"""One foreground attempt, with a settling check before the normal owner prompt."""
from pathlib import Path
import sys
import time

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from macbench.resources import query, memory_bytes
from tools import abc_main

GIB = 2**30


def ready():
    total = int(query("/usr/sbin/sysctl", "-n", "hw.memsize"))
    streak = 0
    for i in range(31):
        room = (total - memory_bytes()) / GIB
        normal = query("/usr/sbin/sysctl", "-n", "kern.memorystatus_vm_pressure_level") == "1"
        streak = streak + 1 if normal and room >= 22 else 0
        if i % 5 == 0 or streak == 6:
            print(f"Host estimate {room:.2f} GiB · normal pressure {normal} · stable samples {streak}/6")
        if streak == 6:
            return True
        if i < 30:
            time.sleep(2)
    if not normal:
        raise RuntimeError("Memory pressure still elevated · deferred before launch")
    return False


def explain(exc):
    # Read only the failed sample after unwinding. Never dump frame contents or credentials.
    tb = exc.__traceback__
    while tb:
        frame = tb.tb_frame
        if frame.f_code.co_name in ("poll", "validate_state", "check_room"):
            values = frame.f_locals
            s = values.get("sample", values.get("s"))
            if isinstance(s, dict) and "pressure" in s:
                flags = ["ac", "local"] if frame.f_code.co_name == "check_room" else [
                    "fresh", "ac", "permission", "exclusive", "local"]
                failed = [k for k in flags if s.get(k) is not True]
                if s.get("foreign"):
                    failed.append("unaccounted server traffic")
                if s["pressure"] != "normal":
                    failed.append("memory pressure")
                if "disk" in s and s["disk"] < 10 * GIB:
                    failed.append("disk space")
                return ", ".join(failed) or "check host and server identity"
        tb = tb.tb_next
    return "sample unavailable"


def run():
    if not (sys.stdin.isatty() and sys.stdout.isatty()):
        raise RuntimeError("Start in Mac Terminal")
    if not ready():
        print("Below the 22 GiB target · deferring to standard admission checks.")
    sys.argv = [abc_main.__file__, "run", "--repeat", "3", "--b-minutes", "99",
                "--claude-profile", "matched-no-header"]
    abc_main.main()
    return 0


if __name__ == "__main__":
    try:
        sys.exit(run())
    except KeyboardInterrupt:
        print("STOP · inspect status and cleanup receipts", file=sys.stderr)
        sys.exit(130)
    except Exception as exc:
        reason = str(exc) if isinstance(exc, (ValueError, RuntimeError, OSError)) else type(exc).__name__
        if reason == "Host guard":
            reason += " · " + explain(exc)
        print("HOLD ·", reason[:280], file=sys.stderr)
        sys.exit(3)
