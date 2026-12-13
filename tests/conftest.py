import os
import sys
import tempfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
_d = tempfile.mkdtemp()
os.environ["CAREVAULT_DB"] = os.path.join(_d, "t.db")
os.environ["CAREVAULT_UPLOADS"] = os.path.join(_d, "up")
os.environ["CAREVAULT_SECRET"] = "test-secret"
