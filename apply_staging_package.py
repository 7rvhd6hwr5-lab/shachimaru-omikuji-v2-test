"""Apply only the verified omikuji staging package; never write to main."""
import hashlib
from pathlib import Path
import subprocess
import sys
import zipfile

BRANCH = "staging/rabea-naro-20270101"
SHA256 = "5ae6d2a7197acd2f068a2f6a4e850dc00604be21e921737cad781ce694eeeec9"
FILES = {
    "Dockerfile", "test_naro_animation.py", "animation.py", "test_animation.py",
    "fortune_content.py", "fortune_rules.py", "test_fortune_content.py",
    "fortunes.json", "animations/naro_special1.gif", "animations/naro_special2.gif",
    "animations/naro_special3.gif", "staging_smoke.py",
}

def git(*args):
    return subprocess.check_output(["git", *args], text=True).strip()

def main():
    if len(sys.argv) != 2:
        raise SystemExit("Usage: python3 apply_staging_package.py /path/to/omikuji_staging_update.zip")
    archive = Path(sys.argv[1]).resolve()
    root = Path(git("rev-parse", "--show-toplevel")).resolve()
    if git("branch", "--show-current") != BRANCH:
        raise SystemExit("REFUSED: switch to " + BRANCH)
    remote = git("remote", "get-url", "origin")
    if not remote.rstrip("/").removesuffix(".git").endswith("7rvhd6hwr5-lab/shachimaru-omikuji-v2-test"):
        raise SystemExit("REFUSED: unexpected origin")
    if git("status", "--porcelain", "--untracked-files=no"):
        raise SystemExit("REFUSED: existing tracked changes")
    if hashlib.sha256(archive.read_bytes()).hexdigest() != SHA256:
        raise SystemExit("REFUSED: archive checksum mismatch")
    with zipfile.ZipFile(archive) as z:
        names = z.namelist()
        if len(names) != len(FILES) or set(names) != FILES or z.testzip() is not None:
            raise SystemExit("REFUSED: invalid archive")
        for name in sorted(FILES):
            path = root / name
            if not path.resolve().is_relative_to(root) or path.is_symlink():
                raise SystemExit("REFUSED: unsafe path " + name)
            if path.exists() and not git("ls-files", "--", name):
                raise SystemExit("REFUSED: existing untracked file " + name)
        for name in sorted(FILES):
            path = root / name
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_bytes(z.read(name))
    subprocess.run(["git", "add", "--", *sorted(FILES)], cwd=root, check=True)
    subprocess.run(["git", "diff", "--cached", "--stat"], cwd=root, check=True)
    if not git("diff", "--cached", "--name-only"):
        print("No changes to commit.")
        return
    subprocess.run(["git", "commit", "-m", "Apply verified Rabea/Naro staging package"], cwd=root, check=True)
    subprocess.run(["git", "push", "origin", "HEAD:refs/heads/" + BRANCH], cwd=root, check=True)
    print("Staging branch updated. Main was not changed.")

if __name__ == "__main__":
    main()
