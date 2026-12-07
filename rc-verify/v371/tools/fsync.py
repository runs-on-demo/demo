"""Time fsync, fdatasync and sync_file_range on the root disk and assert
whether they return at once (expect=noop) or reach the disk (expect=real)."""
import ctypes, os, sys, time

expect = sys.argv[1]
path = sys.argv[2] if len(sys.argv) > 2 else os.path.expanduser("~/fsync-probe")
n = 1000
libc = ctypes.CDLL(None, use_errno=True)
SYNC_ALL = 1 | 2 | 4  # WAIT_BEFORE | WRITE | WAIT_AFTER


def timed(name, call):
    fd = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o644)
    start = time.perf_counter()
    for _ in range(n):
        os.write(fd, b"x" * 4096)
        rc = call(fd)
        if rc not in (None, 0):
            raise OSError(ctypes.get_errno(), name)
    elapsed = time.perf_counter() - start
    os.close(fd)
    print(f"{name}: {n} calls after 4 KiB writes in {elapsed * 1000:.0f} ms")
    return elapsed


results = {
    "fsync": timed("fsync", os.fsync),
    "fdatasync": timed("fdatasync", os.fdatasync),
    "sync_file_range": timed("sync_file_range", lambda fd: libc.sync_file_range(fd, 0, 0, SYNC_ALL)),
}
os.unlink(path)
bad = []
for name, t in results.items():
    if expect == "noop" and t > 0.1:
        bad.append(f"{name} took {t * 1000:.0f} ms, want it to return at once")
    if expect == "real" and t < (0.1 if name == "sync_file_range" else 0.2):
        bad.append(f"{name} took {t * 1000:.0f} ms, want it to reach the disk")
for b in bad:
    print("::error::" + b)
sys.exit(1 if bad else 0)
