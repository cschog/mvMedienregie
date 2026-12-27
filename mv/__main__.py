import os
import sys
import json
if sys.argv[1:] == ["--restore"]:
    if os.getuid()==0:
        raise SystemExit("Als angemeldeter Desktop-Benutzer ausführen, nicht als root.")
    from .core import Journal
    result=Journal().restore()
    print(json.dumps(result,ensure_ascii=False,indent=2))
    sys.exit(0 if result["status"]=="restored" else 1)
elif sys.argv[1:]:
    raise SystemExit("Aufruf: mv-medienregie [--restore]")
else:
    from .gui import main
    main()
