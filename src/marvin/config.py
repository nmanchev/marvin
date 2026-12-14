from pathlib import Path

import yaml


MARV_FILE = "MARV.md"
NOTES_FILE = "NOTES.md"

# Frontmatter keys that are NOT Ollama generation options
NON_OPTION_KEYS = {"model", "thinking"}


def load_marv(path: Path | None = None) -> tuple[dict, str] | None:
    """Load MARV.md — returns (config_dict, system_prompt) or None if missing."""
    filepath = path or Path(MARV_FILE)
    if not filepath.exists():
        return None

    text = filepath.read_text()
    config, body = _parse_frontmatter(text)
    return config, body.strip()


def save_marv_field(key: str, value, path: Path | None = None):
    """Update a single frontmatter field in MARV.md, preserving everything else."""
    filepath = path or Path(MARV_FILE)
    if not filepath.exists():
        # Create minimal MARV.md with just this field
        frontmatter = yaml.dump({key: value}, default_flow_style=False).strip()
        filepath.write_text(f"---\n{frontmatter}\n---\n")
        return

    text = filepath.read_text()
    config, body = _parse_frontmatter(text)
    config[key] = value
    frontmatter = yaml.dump(config, default_flow_style=False).strip()
    filepath.write_text(f"---\n{frontmatter}\n---\n\n{body}")


def load_notes(path: Path | None = None) -> str | None:
    """Load NOTES.md contents, or None if missing."""
    filepath = path or Path(NOTES_FILE)
    if not filepath.exists():
        return None
    return filepath.read_text()


def save_notes(content: str, path: Path | None = None):
    """Write NOTES.md."""
    filepath = path or Path(NOTES_FILE)
    filepath.write_text(content)


def generate_diff(old: str, new: str) -> str:
    """Generate a simple +/- diff between old and new text."""
    old_lines = old.splitlines()
    new_lines = new.splitlines()
    import difflib
    diff = difflib.unified_diff(old_lines, new_lines, lineterm="", n=2)
    # Skip the --- / +++ header lines, keep only content
    lines = []
    for line in diff:
        if line.startswith("---") or line.startswith("+++"):
            continue
        lines.append(line)
    return "\n".join(lines) if lines else "(no changes)"


def _parse_frontmatter(text: str) -> tuple[dict, str]:
    """Parse YAML frontmatter from markdown. Returns (config, body)."""
    if not text.startswith("---"):
        return {}, text

    parts = text.split("---", 2)
    if len(parts) < 3:
        return {}, text

    try:
        config = yaml.safe_load(parts[1]) or {}
    except yaml.YAMLError:
        config = {}

    body = parts[2].strip()
    return config, body
