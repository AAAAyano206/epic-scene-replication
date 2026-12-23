"""Render only the first 204 physical states before committing a full run."""
from pathlib import Path
import sys

from asset import Q, ROOT, install


def main() -> None:
    module, _ = install()
    target = ROOT / ".runtime/g37/asset/preview"
    target.mkdir(parents=True, exist_ok=True)
    sys.argv[:] = [sys.argv[0], str(target)]
    module.main(False)


if __name__ == "__main__":
    main()
