"""Check workspace and temporary-drive capacity before large release operations."""
import argparse
import shutil
import tempfile
from pathlib import Path

parser = argparse.ArgumentParser(description=__doc__)
parser.add_argument('--minimum-mib', type=int, default=2048)
parser.add_argument('paths', type=Path, nargs='*')
args = parser.parse_args()
if args.minimum_mib <= 0:
    parser.error('minimum free space must be positive')

enough = True
for path in dict.fromkeys(path.resolve() for path in [*args.paths, Path(tempfile.gettempdir())]):
    existing = next((p for p in (path, *path.parents) if p.exists()), None)
    if existing is None:
        print(f'{path}: drive unavailable.')
        enough = False
        continue
    free_mib = shutil.disk_usage(existing).free // (1024 * 1024)
    print(f'{path}: {free_mib:,} MiB free')
    if free_mib < args.minimum_mib:
        print(f'Insufficient space: this operation needs at least {args.minimum_mib:,} MiB free.')
        enough = False
raise SystemExit(0 if enough else 1)
