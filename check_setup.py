"""Identify missing dependencies before the Windows launcher starts."""
from importlib.metadata import version, PackageNotFoundError
from pathlib import Path

def missing_packages():
    missing=[]
    for row in Path(__file__).with_name("requirements.txt").read_text().splitlines():
        name=row.strip().split(">")[0]
        if not name:
            continue
        try:
            installed=version(name)
            if name=="streamlit" and not ( (1,50)<=tuple(map(int,installed.split(".")[:2]))<(1,69) ):
                missing.append(row)
        except (PackageNotFoundError,ValueError):
            missing.append(row)
    return missing

if __name__=="__main__":
    missing=missing_packages()
    if missing:
        print("Setup required for",", ".join(missing))
        raise SystemExit(1)
    print("StudyMate dependencies found.")
