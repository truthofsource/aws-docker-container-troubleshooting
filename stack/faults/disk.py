"""Fill only the dedicated 8 MiB lab tmpfs, or remove the synthetic filler."""
import errno
import os
from pathlib import Path
import sys

mount = Path("/lab-data")
filler = mount / "synthetic-filler"
entry = next(
    (line for line in Path("/proc/self/mountinfo").read_text().splitlines()
     if line.split(" ", 5)[4] == str(mount)),
    "",
)
if " - tmpfs " not in entry or not os.path.ismount(mount):
    sys.exit("Refusing to write outside the dedicated tmpfs.")
size = os.statvfs(mount)
if size.f_blocks * size.f_frsize > 8 * 1024 * 1024:
    sys.exit("Refusing to fill a mount larger than 8 MiB.")
if sys.argv[1:] == ["clear"]:
    filler.unlink(missing_ok=True)
    print("Synthetic filler removed.")
elif sys.argv[1:] == ["fill"]:
    try:
        with filler.open("xb", buffering=0) as handle:
            block = b"\0" * (256 * 1024)
            for _ in range(33):
                handle.write(block)
    except OSError as exc:
        if exc.errno != errno.ENOSPC:
            raise
        print("Expected ENOSPC on the dedicated 8 MiB lab tmpfs.")
    else:
        sys.exit("No ENOSPC observed within the bounded write.")
else:
    sys.exit("Pass fill or clear.")
