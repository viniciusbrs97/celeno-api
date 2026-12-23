"""The configuration fails loudly: a missing required variable stops the start."""
import os
import subprocess
import sys


def test_the_front_url_is_required():
    """Without it, invite links would point to a developer's machine."""
    env = {name: value for name, value in os.environ.items() if name != 'FRONT_URL'}
    started = subprocess.run([sys.executable, '-c', 'import app.core.config'], env=env, capture_output=True, text=True,
                             check=False)
    assert started.returncode != 0
    assert "KeyError: 'FRONT_URL'" in started.stderr
