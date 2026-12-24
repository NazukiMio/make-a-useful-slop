"""Run a command on a real pseudo-terminal, the way a person would, and relay its output."""

import os
import pty
import subprocess
import sys

master, slave = pty.openpty()
proc = subprocess.Popen(sys.argv[1:], stdin=slave, stdout=slave, stderr=slave)
os.close(slave)
while True:
    try:
        chunk = os.read(master, 65536)
    except OSError:
        break
    if not chunk:
        break
    sys.stdout.buffer.write(chunk.replace(b'\r\n', b'\n'))
sys.exit(proc.wait())
