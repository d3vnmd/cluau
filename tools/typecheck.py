#!/usr/bin/env python3
"""
Type-check every Luau template with luau-lsp in --!strict, laid out the way the templates' headers say they live in a
place (ReplicatedStorage/Shared, ServerScriptService/Services, StarterPlayerScripts/Controllers, ...).

    python3 tools/typecheck.py --lsp /path/to/luau-lsp --definitions /path/to/globalTypes.d.luau

Get the tools (both from the luau-lsp GitHub project):
    https://github.com/JohnnyMorganz/luau-lsp/releases/latest/download/luau-lsp-linux-x86_64.zip   (or -macos / -win64)
    https://raw.githubusercontent.com/JohnnyMorganz/luau-lsp/main/scripts/globalTypes.None.d.luau

The script writes a Rojo-style sourcemap so `require(script.Parent:WaitForChild("X"))` resolves, then runs
`luau-lsp analyze`. Exit code 1 on any diagnostic.
"""
from __future__ import annotations

import argparse
import json
import os
import subprocess
import sys
import tempfile

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
TEMPLATES = os.path.join(ROOT, "skills", "cluau", "templates")

# template folder → place path (service first). Files named *.server.luau / *.client.luau are Scripts/LocalScripts.
LAYOUT = {
    "shared": ["ReplicatedStorage", "Shared"],
    "ui": ["ReplicatedStorage", "Shared", "UI"],
    "server": ["ServerScriptService", "Services"],
    "client": ["StarterPlayer", "StarterPlayerScripts", "Controllers"],
}
# Entry scripts sit one level above their folder's modules.
ENTRY_PARENT = {
    "Main.server.luau": ["ServerScriptService"],
    "Main.client.luau": ["StarterPlayer", "StarterPlayerScripts"],
}
CONTAINER_CLASS = {"StarterPlayerScripts": "StarterPlayerScripts"}


def node(name: str, class_name: str) -> dict:
    return {"name": name, "className": class_name, "children": []}


def child(parent: dict, name: str, class_name: str) -> dict:
    for c in parent["children"]:
        if c["name"] == name:
            return c
    made = node(name, class_name)
    parent["children"].append(made)
    return made


def build_sourcemap() -> dict:
    game = node("Game", "DataModel")
    for folder, place in LAYOUT.items():
        directory = os.path.join(TEMPLATES, folder)
        if not os.path.isdir(directory):
            continue
        for file in sorted(os.listdir(directory)):
            if not file.endswith(".luau"):
                continue
            path = ENTRY_PARENT.get(file, place)
            parent = game
            for depth, segment in enumerate(path):
                # services are their own class; StarterPlayerScripts is a container class; the rest are Folders
                cls = segment if depth == 0 else CONTAINER_CLASS.get(segment, "Folder")
                parent = child(parent, segment, cls)
            if file.endswith(".server.luau"):
                name, cls = file[: -len(".server.luau")], "Script"
            elif file.endswith(".client.luau"):
                name, cls = file[: -len(".client.luau")], "LocalScript"
            else:
                name, cls = file[: -len(".luau")], "ModuleScript"
            script = child(parent, name, cls)
            script["filePaths"] = [os.path.relpath(os.path.join(directory, file), ROOT)]
    # Folders the templates create or expect at runtime (Remotes, Config values) are found with WaitForChild and are
    # typed as Instance — that's correct, and the code checks them with IsA.
    return game


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--lsp", default=os.environ.get("LUAU_LSP", "luau-lsp"))
    parser.add_argument("--definitions", default=os.environ.get("LUAU_DEFINITIONS"), required=os.environ.get("LUAU_DEFINITIONS") is None)
    parser.add_argument("--sourcemap-out", help="also write the sourcemap here (for editors)")
    args = parser.parse_args(argv)

    sourcemap = build_sourcemap()
    with tempfile.NamedTemporaryFile("w", suffix=".json", delete=False, dir=ROOT, prefix=".sourcemap-") as fh:
        json.dump(sourcemap, fh)
        sourcemap_path = fh.name
    if args.sourcemap_out:
        with open(args.sourcemap_out, "w", encoding="utf-8") as out:
            json.dump(sourcemap, out, indent=1)
    files = [p for entry in walk(sourcemap) for p in entry.get("filePaths", [])]
    try:
        result = subprocess.run(
            [args.lsp, "analyze", f"--definitions={args.definitions}", f"--sourcemap={sourcemap_path}", *files],
            cwd=ROOT, capture_output=True, text=True,
        )
    finally:
        os.unlink(sourcemap_path)
    lines = [ln for ln in (result.stdout + result.stderr).splitlines() if ln and not ln.startswith(("[INFO]", "[WARN]"))]
    for ln in lines:
        print(ln)
    print(f"cluau-typecheck: {len(files)} file(s), {len(lines)} diagnostic(s)", file=sys.stderr)
    return 1 if lines or result.returncode not in (0, 1) else 0


def walk(n: dict):
    yield n
    for c in n["children"]:
        yield from walk(c)


if __name__ == "__main__":
    sys.exit(main())
