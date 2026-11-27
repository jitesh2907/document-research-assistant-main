from __future__ import annotations

from pathlib import Path
import sys

BACKEND_ROOT = Path(__file__).resolve().parent.parent
if str(BACKEND_ROOT) not in sys.path:
    sys.path.insert(0, str(BACKEND_ROOT))

from app.services.sample_workspace import create_built_in_sample_pdfs


if __name__ == "__main__":
    out = BACKEND_ROOT.parent / "sample_papers"
    paths = create_built_in_sample_pdfs(out)
    print("Generated built-in sample PDFs:")
    for p in paths:
        print(f"- {p}")
