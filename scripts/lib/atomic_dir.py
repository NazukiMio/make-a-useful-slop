import ctypes
import errno
import os
import sys


def atomic_swap(stage, target, upgrade):
    libc = ctypes.CDLL(None, use_errno=True)
    ctypes.set_errno(0)
    source = os.fsencode(stage)
    dest = os.fsencode(target)
    # Exchange the directories for upgrades and require an absent target for fresh installs.
    result = -1
    failure = errno.ENOSYS
    if sys.platform == 'darwin' and hasattr(libc, 'renamex_np'):
        result = libc.renamex_np(source, dest, 2 if upgrade else 4)
    elif sys.platform.startswith('linux') and hasattr(libc, 'renameat2'):
        result = libc.renameat2(-100, source, -100, dest, 2 if upgrade else 1)
    if result == 0:
        return
    failure = ctypes.get_errno() or failure
    if not upgrade and failure in (errno.ENOSYS, errno.EINVAL, errno.ENOTSUP):
        if os.path.lexists(target):
            raise ValueError(f'Destination already exists: {target}')
        os.rename(stage, target)
        return
    raise ValueError(f'Could not atomically publish {target}: {os.strerror(failure)}')
