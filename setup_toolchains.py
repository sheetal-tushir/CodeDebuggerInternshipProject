"""
setup_toolchains.py
===================
Automatic Environment Setup & Toolchain Bootstrap Utility for CodeDebugger.

Detects missing compilers, interpreters, and runtime tools on Windows, Linux, and macOS.
Provides safe, official bootstrap routes using available package managers (npm, winget, scoop, choco)
and project-local portable tool directories (.tools/, toolchains/, runtime/).
"""

import argparse
import json
import os
import shutil
import subprocess
import sys
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

# Official package identifiers for supported package managers
OFFICIAL_TOOL_PACKAGES = {
    "typescript": {
        "npm": "typescript tsx",
        "winget": "OpenJS.NodeJS",
        "scoop": "nodejs",
        "choco": "nodejs",
        "description": "TypeScript Compiler (tsc) and Runtime (tsx)",
    },
    "go": {
        "winget": "GoLang.Go",
        "scoop": "go",
        "choco": "golang",
        "description": "Go Compiler & Toolchain",
    },
    "rust": {
        "winget": "Rustlang.Rustup",
        "scoop": "rustup",
        "choco": "rustup.install",
        "description": "Rust Compiler (rustc) & Cargo",
    },
    "ruby": {
        "winget": "RubyInstallerTeam.RubyWithDevKit.3.2",
        "scoop": "ruby",
        "choco": "ruby",
        "description": "Ruby Interpreter & DevKit",
    },
    "php": {
        "winget": "PHP.PHP.8.3",
        "scoop": "php",
        "choco": "php",
        "description": "PHP CLI Interpreter",
    },
    "c_cpp": {
        "winget": "MSYS2.MSYS2",
        "scoop": "gcc",
        "choco": "mingw",
        "description": "GCC / G++ C/C++ Compiler Suite",
    },
    "java": {
        "winget": "Microsoft.OpenJDK.17",
        "scoop": "openjdk17",
        "choco": "openjdk17",
        "description": "Java Development Kit (JDK 17)",
    },
}


def detect_package_managers() -> Dict[str, Optional[str]]:
    """Detect available package managers on the current system."""
    managers: Dict[str, Optional[str]] = {}
    for pm in ["npm", "winget", "scoop", "choco", "brew", "apt-get"]:
        path = shutil.which(pm)
        if not path and sys.platform == "win32":
            win_candidates = [
                os.path.expanduser(rf"~\AppData\Local\Microsoft\WindowsApps\{pm}.exe"),
                os.path.expanduser(rf"~\AppData\Roaming\npm\{pm}.cmd"),
                rf"C:\Program Files\nodejs\{pm}.cmd",
                rf"C:\ProgramData\chocolatey\bin\{pm}.exe",
                os.path.expanduser(rf"~\scoop\shims\{pm}.exe"),
            ]
            for wc in win_candidates:
                if os.path.isfile(wc):
                    path = wc
                    break
        managers[pm] = path
    return managers


def get_available_package_managers() -> List[str]:
    """Return list of available package manager names."""
    detected = detect_package_managers()
    return [pm for pm, path in detected.items() if path is not None]


def install_typescript_via_npm() -> Tuple[bool, str]:
    """Safely install typescript and tsx globally via npm."""
    npm_path = shutil.which("npm")
    if not npm_path and sys.platform == "win32":
        candidates = [
            rf"C:\Program Files\nodejs\npm.cmd",
            os.path.expanduser(rf"~\AppData\Roaming\npm\npm.cmd"),
        ]
        for c in candidates:
            if os.path.isfile(c):
                npm_path = c
                break

    if not npm_path:
        return False, "npm is not installed on this system. Install Node.js first."

    try:
        cmd = [npm_path, "install", "-g", "typescript", "tsx"]
        res = subprocess.run(cmd, capture_output=True, text=True, timeout=120)
        if res.returncode == 0:
            # Update PATH with npm global dir
            if sys.platform == "win32":
                npm_global = os.path.expanduser(r"~\AppData\Roaming\npm")
                if os.path.exists(npm_global) and npm_global not in os.environ.get("PATH", ""):
                    os.environ["PATH"] = npm_global + os.pathsep + os.environ.get("PATH", "")
            return True, "TypeScript (tsc) and TSX runtime installed successfully via npm!"
        return False, f"npm install failed: {res.stderr or res.stdout}"
    except Exception as exc:
        return False, f"Error running npm install: {exc}"


def install_package_winget(package_id: str) -> Tuple[bool, str]:
    """Safely install a toolchain package via Windows Package Manager (winget)."""
    winget = shutil.which("winget") or os.path.expanduser(r"~\AppData\Local\Microsoft\WindowsApps\winget.exe")
    if not os.path.exists(str(winget)):
        return False, "winget is not available on this system."

    try:
        cmd = [str(winget), "install", "--id", package_id, "-e", "--accept-package-agreements", "--accept-source-agreements", "--scope", "user"]
        res = subprocess.run(cmd, capture_output=True, text=True, timeout=300)
        if res.returncode == 0:
            return True, f"Successfully installed {package_id} via winget."
        return False, f"winget install returned code {res.returncode}: {res.stderr or res.stdout}"
    except Exception as exc:
        return False, f"Error executing winget: {exc}"


def get_installation_commands() -> Dict[str, Dict[str, str]]:
    """Return explicit CLI installation commands for all supported languages."""
    pms = get_available_package_managers()
    commands: Dict[str, Dict[str, str]] = {}

    for lang, info in OFFICIAL_TOOL_PACKAGES.items():
        lang_cmds: Dict[str, str] = {}
        if "npm" in pms and "npm" in info:
            lang_cmds["npm"] = f"npm install -g {info['npm']}"
        if "winget" in pms and "winget" in info:
            lang_cmds["winget"] = f"winget install --id {info['winget']} -e --accept-package-agreements --scope user"
        if "scoop" in pms and "scoop" in info:
            lang_cmds["scoop"] = f"scoop install {info['scoop']}"
        if "choco" in pms and "choco" in info:
            lang_cmds["choco"] = f"choco install {info['choco']} -y"
        commands[lang] = lang_cmds

    return commands


def self_diagnostic_report() -> Dict[str, Any]:
    """Run full self-diagnostic and return structured toolchain status for all languages."""
    try:
        import sandbox
        sandbox.discover_toolchains()
        return sandbox.get_all_toolchains_diagnostic()
    except Exception as exc:
        return {"error": str(exc)}


def print_diagnostic_table():
    """Print clean terminal diagnostic status table."""
    diag = self_diagnostic_report()
    if "error" in diag:
        print(f"Diagnostic error: {diag['error']}")
        return

    print("=" * 80)
    print(f"{'LANGUAGE':12s} | {'TOOL':10s} | {'STATUS':10s} | {'VERSION':15s} | {'EXECUTION':10s} | {'PATH'}")
    print("-" * 80)

    for lang, info in sorted(diag.items()):
        status = info.get("status", "UNKNOWN")
        tool = info.get("tool") or "-"
        version = (info.get("version") or "-")[:15]
        exec_sup = "YES" if info.get("execution_supported") else "NO"
        path = info.get("path") or (f"Missing ({info.get('reason', '')})"[:35])
        print(f"{lang:12s} | {tool:10s} | {status:10s} | {version:15s} | {exec_sup:10s} | {path}")

    print("=" * 80)
    pms = get_available_package_managers()
    print(f"Available Package Managers: {', '.join(pms) if pms else 'None detected'}")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="CodeDebugger Toolchain Setup & Diagnostic Utility")
    parser.add_argument("--status", action="store_true", help="Show full toolchain diagnostic status table")
    parser.add_argument("--install-ts", action="store_true", help="Install TypeScript (tsc and tsx) via npm")
    parser.add_argument("--install-winget", metavar="PACKAGE_ID", help="Install a toolchain package via winget")
    parser.add_argument("--commands", action="store_true", help="Print installation commands for missing toolchains")

    args = parser.parse_args()

    if args.install_ts:
        print("Installing TypeScript via npm...")
        ok, msg = install_typescript_via_npm()
        print(msg)
        try:
            import sandbox
            sandbox.discover_toolchains()
        except Exception:
            pass
    elif args.install_winget:
        print(f"Installing {args.install_winget} via winget...")
        ok, msg = install_package_winget(args.install_winget)
        print(msg)
    elif args.commands:
        cmds = get_installation_commands()
        print(json.dumps(cmds, indent=2))
    else:
        print_diagnostic_table()
