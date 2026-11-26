# ============================================================
#  MiniMax H3 - ONE CLICK on Kaggle  (free T4 x2 GPU)
#  Repo: github.com/phadmahadev-ops/ai-video-generator
#  Before Run All:
#    1) Settings -> Accelerator: GPU T4 x2 ; Internet: On
#    2) Settings -> Add Input: attach your Dataset with the 5 model files
#    3) Edit config.py in the GitHub repo: photo, speech, seeds (optional)
#  Then: Run All. Waiting 5-15 min is normal.
# ============================================================
import os, sys, subprocess
from pathlib import Path

REPO_URL = "https://github.com/phadmahadev-ops/ai-video-generator.git"
DEST = Path("/kaggle/working/ai-video-generator")

if not (DEST / ".git").exists():
    print("Cloning your GitHub repo ...", flush=True)
    subprocess.run(["git", "clone", "-q", REPO_URL, str(DEST)], check=True)
else:
    print("Updating your GitHub repo ...", flush=True)
    subprocess.run(["git", "-C", str(DEST), "pull", "--ff-only", "-q"], check=False)

os.environ["H3_REPO_DIR"] = str(DEST)
sys.path.insert(0, str(DEST / "minimax-h3-kaggle"))
import run_pipeline
run_pipeline.main()
