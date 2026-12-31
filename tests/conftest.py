import os, tempfile
os.environ.setdefault("SHIFTGUARD_DB", os.path.join(tempfile.mkdtemp(prefix="sg-test-"), "test.db"))
