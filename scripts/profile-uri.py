import sys
from pathlib import Path

print(Path(sys.argv[1]).resolve().as_uri())
