"""Write the final report each of a group's targets would get, without saving or sending.

Run with:  .venv/bin/python -m scripts.preview_report <group_id> [out_dir]

Nothing is written to the database and nothing is posted: the image and the caption land
in out_dir (default ./report-preview) to be looked at.
"""

import sys
from pathlib import Path

from sqlmodel import Session

from app.infra.db import engine
from app.services.report import preview


def main() -> None:
    if len(sys.argv) < 2:
        sys.exit(__doc__)
    group_id = int(sys.argv[1])
    out_dir = Path(sys.argv[2]) if len(sys.argv) > 2 else Path("report-preview")
    with Session(engine) as session:
        images = preview(session, group_id, out_dir)
    for image in images:
        print(f"wrote {image} and its caption next to it")


if __name__ == "__main__":
    main()
