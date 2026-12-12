"""Genera configuraciones locales usando el Python que ejecuta este script."""
import json
import sys
from pathlib import Path


def main():
    base = Path(__file__).resolve().parent
    config = {"command": sys.executable, "args": [str(base / "server.py")]}
    manifest = json.loads((base / "manifest.json").read_text(encoding="utf-8"))
    manifest["server"]["mcp_config"] = config
    files = {
        "manifest.local.json": manifest,
        "mcp_config.local.json": {"mcpServers": {"sqlserver-local": config}},
    }
    for name, content in files.items():
        (base / name).write_text(
            json.dumps(content, indent=2, ensure_ascii=False) + "\n", encoding="utf-8"
        )
        print(f"Creado: {name}")


if __name__ == "__main__":
    main()
