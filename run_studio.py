"""Windows zipapp entry point. No default browser launch or background services outside loopback."""
import json
import sys
from workbench.core import Problem

def start():
    if sys.argv[1:2] == ['native']:
        import flow
        sys.argv.pop(1)
        flow.main()
    elif sys.argv[1:] == ['_local_worker']:
        from workbench.planner import child
        child()
    else:
        from workbench.server import main
        main()

if __name__ == '__main__':
    try:
        start()
    except (Problem, ValueError, OSError) as exc:
        detail = str(exc) if isinstance(exc, Problem) else type(exc).__name__
        print(json.dumps(dict(error=detail), ensure_ascii=False))
        sys.exit(3)
