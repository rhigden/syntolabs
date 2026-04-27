"""
Cross-platform file locking compatibility shim.
Uses fcntl on Unix, portalocker on Windows.
"""
import sys

if sys.platform == "win32":
    from portalocker import lock, unlock, LOCK_SH, LOCK_EX, LOCK_NB, LOCK_UN

    def flock(fd, operation):
        if operation == LOCK_UN:
            unlock(fd)
        else:
            lock(fd, operation)

else:
    from fcntl import flock, LOCK_SH, LOCK_EX, LOCK_NB, LOCK_UN
