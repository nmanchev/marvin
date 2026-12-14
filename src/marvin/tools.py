import os
from glob import glob
from pathlib import Path

from ddgs import DDGS


# Tool definitions sent to Ollama
TOOL_DEFINITIONS = [
    {
        "type": "function",
        "function": {
            "name": "web_search",
            "description": "Search the web for current information. Use this when the user asks about something you don't know, need up-to-date information, or need to look something up.",
            "parameters": {
                "type": "object",
                "required": ["query"],
                "properties": {
                    "query": {
                        "type": "string",
                        "description": "The search query",
                    },
                    "max_results": {
                        "type": "integer",
                        "description": "Maximum number of results to return (default 5)",
                    },
                },
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "file_read",
            "description": "Read the contents of a file. Use relative paths from the current working directory or absolute paths.",
            "parameters": {
                "type": "object",
                "required": ["path"],
                "properties": {
                    "path": {
                        "type": "string",
                        "description": "Path to the file to read",
                    },
                },
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "file_write",
            "description": "Write content to a file. Creates the file if it doesn't exist. Creates parent directories as needed.",
            "parameters": {
                "type": "object",
                "required": ["path", "content"],
                "properties": {
                    "path": {
                        "type": "string",
                        "description": "Path to the file to write",
                    },
                    "content": {
                        "type": "string",
                        "description": "Content to write to the file",
                    },
                },
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "directory_list",
            "description": "List contents of a directory. Defaults to the current working directory.",
            "parameters": {
                "type": "object",
                "properties": {
                    "path": {
                        "type": "string",
                        "description": "Directory path to list (default: current directory)",
                    },
                },
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "file_find",
            "description": "Find files matching a glob pattern. Searches recursively by default.",
            "parameters": {
                "type": "object",
                "required": ["pattern"],
                "properties": {
                    "pattern": {
                        "type": "string",
                        "description": "Glob pattern to match, e.g. '*.py', '**/*.md', 'src/**/*.js'",
                    },
                    "path": {
                        "type": "string",
                        "description": "Starting directory (default: current directory)",
                    },
                },
            },
        },
    },
]

# Registry of executable tool functions
TOOL_REGISTRY = {}


def register_tool(name: str):
    def decorator(fn):
        TOOL_REGISTRY[name] = fn
        return fn
    return decorator


def execute_tool(name: str, arguments: dict) -> str:
    fn = TOOL_REGISTRY.get(name)
    if not fn:
        return f"Error: unknown tool '{name}'"
    try:
        return fn(**arguments)
    except Exception as e:
        return f"Error executing {name}: {e}"


@register_tool("web_search")
def web_search(query: str, max_results: int = 5) -> str:
    results = DDGS().text(query, max_results=max_results)
    if not results:
        return "No results found."
    lines = []
    for r in results:
        lines.append(f"**{r['title']}**")
        lines.append(r.get("body", ""))
        lines.append(r.get("href", ""))
        lines.append("")
    return "\n".join(lines)


@register_tool("file_read")
def file_read(path: str) -> str:
    p = Path(path).expanduser()
    if not p.exists():
        return f"Error: file not found: {path}"
    if not p.is_file():
        return f"Error: not a file: {path}"
    try:
        return p.read_text()
    except UnicodeDecodeError:
        return f"Error: binary file, cannot read as text: {path}"


@register_tool("file_write")
def file_write(path: str, content: str) -> str:
    p = Path(path).expanduser()
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(content)
    return f"Written {len(content)} bytes to {path}"


@register_tool("directory_list")
def directory_list(path: str = ".") -> str:
    p = Path(path).expanduser()
    if not p.exists():
        return f"Error: directory not found: {path}"
    if not p.is_dir():
        return f"Error: not a directory: {path}"
    entries = sorted(p.iterdir())
    if not entries:
        return "(empty directory)"
    lines = []
    for e in entries:
        suffix = "/" if e.is_dir() else ""
        lines.append(f"{e.name}{suffix}")
    return "\n".join(lines)


@register_tool("file_find")
def file_find(pattern: str, path: str = ".") -> str:
    p = Path(path).expanduser()
    if not p.exists():
        return f"Error: directory not found: {path}"
    matches = sorted(glob(str(p / pattern), recursive=True))
    if not matches:
        return "No files found."
    # Return relative paths
    base = str(p)
    lines = [os.path.relpath(m, base) for m in matches[:50]]
    if len(matches) > 50:
        lines.append(f"... and {len(matches) - 50} more")
    return "\n".join(lines)
