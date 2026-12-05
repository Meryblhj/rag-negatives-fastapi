import os
from pathlib import Path

# 🔥 Set project root explicitly (place this script in rag-negatives-fastapi/)
ROOT_DIR = Path(__file__).resolve().parent

# Output file
OUTPUT_FILE = ROOT_DIR / "content" / "all_code.txt"

# Folders to exclude
EXCLUDED_DIRS = {
    "data",                 # Cleaned FastAPI/Python .txt corpus, chunks, and processed pairs
    "outputs",              # Training logs and model run artifacts
    "models",               # Saved checkpoints / fine-tuned models
    "content",              # Output folder for this script
    ".git",
    ".venv",
    "venv",
    "__pycache__",
    ".pytest_cache",
    ".ipynb_checkpoints",
    "dist",
    "build",
}

# Files to exclude (matches filename or relative POSIX path)
EXCLUDED_FILES = {
    ".DS_Store",
    ".env",
    "all_code.txt",
    "copy_files.py",
}

# Files to always include regardless of EXCLUDED_EXTENSIONS
INCLUDED_FILES = {
    "requirements.txt",
}

# Extensions to exclude
EXCLUDED_EXTENSIONS = {
    ".png", ".jpg", ".jpeg", ".gif",        # Training curves in docs/figures/
    ".pdf",                                 # Plan_de_projet_RAG.pdf
    ".jsonl", ".json",                      # Datasets, review samples, and JSON reports/logs
    ".csv",                                 # Pair rank & sample CSVs
    ".txt",                                 # Raw/cleaned text dumps
    ".ipynb",                               # Jupyter notebooks (remove to include)
    ".pkl", ".pt", ".bin", ".safetensors",  # Model weights
    ".zip", ".tar", ".gz",
}


def should_exclude(file_path: Path, relative_path: Path) -> bool:
    if file_path.name in INCLUDED_FILES:
        return False

    return (
        file_path.name in EXCLUDED_FILES
        or relative_path.as_posix() in EXCLUDED_FILES
        or file_path.suffix.lower() in EXCLUDED_EXTENSIONS
    )


def main():
    print(f"📁 Scanning project: {ROOT_DIR}")

    OUTPUT_FILE.parent.mkdir(parents=True, exist_ok=True)

    total_files = 0
    written_files = 0

    with open(OUTPUT_FILE, "w", encoding="utf-8") as out:
        for root, dirs, files in os.walk(ROOT_DIR):
            # 🚫 Exclude unwanted directories and sort for deterministic output
            dirs[:] = sorted(d for d in dirs if d not in EXCLUDED_DIRS)
            files.sort()

            root_path = Path(root)

            for file in files:
                total_files += 1
                file_path = root_path / file
                relative_path = file_path.relative_to(ROOT_DIR)

                if should_exclude(file_path, relative_path):
                    continue

                try:
                    try:
                        content = file_path.read_text(encoding="utf-8")
                    except UnicodeDecodeError:
                        content = file_path.read_text(encoding="latin-1")

                    out.write(f"--- FILE: {relative_path.as_posix()} ---\n\n")
                    out.write(content)
                    out.write("\n\n" + "=" * 80 + "\n\n")

                    written_files += 1

                except Exception as e:
                    out.write(f"--- FILE: {relative_path.as_posix()} (ERROR: {e}) ---\n\n")

    print(f"✅ Done → {OUTPUT_FILE}")
    print(f"📊 Files scanned: {total_files}")
    print(f"📝 Files written: {written_files}")


if __name__ == "__main__":
    main()