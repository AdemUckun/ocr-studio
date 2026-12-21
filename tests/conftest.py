import os
import sys

import pytest

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")


@pytest.hookimpl(wrapper=True, tryfirst=True)
def pytest_sessionfinish(session, exitstatus):
    # Preserve terminal summaries and the final exit status before skipping the
    # known PySide6/shiboken interpreter-shutdown crash.
    result = yield
    sys.stdout.flush()
    sys.stderr.flush()
    os._exit(int(session.exitstatus))
