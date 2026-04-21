#!/usr/bin/env python3

from __future__ import annotations

import argparse
import json
import os
import shutil
import subprocess
import sys
from pathlib import Path
from typing import Any


def fail(message: str) -> None:
    print(f"ERROR: {message}", file=sys.stderr)
    raise SystemExit(1)


def run(command: list[str], check: bool = True, capture_output: bool = False) -> subprocess.CompletedProcess[str]:
    return subprocess.run(
        command,
        check=check,
        text=True,
        capture_output=capture_output,
    )


def ensure_root() -> None:
    if os.geteuid() == 0:
        return

    sudo_path = shutil.which("sudo")
    if not sudo_path:
        fail("This script must be run as root or with sudo available.")

    script_path = str(Path(__file__).resolve())
    os.execvp(sudo_path, [sudo_path, "-E", sys.executable, script_path, *sys.argv[1:]])


def package_installed(package_name: str) -> bool:
    result = run(["dpkg", "-s", package_name], check=False, capture_output=True)
    return result.returncode == 0


def ensure_apt_packages(*packages: str) -> None:
    missing = [package for package in packages if not package_installed(package)]
    if not missing:
        return

    env = os.environ.copy()
    env["DEBIAN_FRONTEND"] = "noninteractive"
    subprocess.run(["apt-get", "update"], check=True, text=True, env=env)
    subprocess.run(["apt-get", "install", "-y", *missing], check=True, text=True, env=env)


def ensure_yaml_support() -> Any:
    try:
        import yaml  # type: ignore

        return yaml
    except ModuleNotFoundError:
        ensure_apt_packages("python3-yaml")
        import yaml  # type: ignore

        return yaml


def load_config(config_path: Path, yaml_module: Any) -> dict[str, Any]:
    with config_path.open("r", encoding="utf-8") as handle:
        config = yaml_module.safe_load(handle) or {}

    if not isinstance(config, dict):
        fail("Config root must be a YAML mapping.")

    return config


def resolve_venv_path(config: dict[str, Any]) -> Path:
    raw_venv_path = config.get("venv_path")
    if raw_venv_path is None or str(raw_venv_path).strip() == "":
        return Path("/path/to/openstack_version")
    return Path(str(raw_venv_path).strip())


def ensure_virtualenv(venv_path: Path) -> None:
    ensure_apt_packages("python3", "python3-venv", "python3-pip", "git")

    if not venv_path.exists():
        venv_path.parent.mkdir(parents=True, exist_ok=True)
        run(["python3", "-m", "venv", str(venv_path)])
        return

    activate_script = venv_path / "bin" / "activate"
    if not activate_script.exists():
        run(["python3", "-m", "venv", str(venv_path)])


def venv_python(venv_path: Path) -> Path:
    python_path = venv_path / "bin" / "python3"
    if not python_path.exists():
        fail(f"Virtualenv python not found at {python_path}")
    return python_path


def get_install_state(venv_path: Path) -> dict[str, str]:
    helper = r"""
import json
import subprocess
from pathlib import Path

try:
    import importlib.metadata as metadata
except ImportError:
    import importlib_metadata as metadata

installed = False
requested_revision = ""
package_version = ""
cli_version = ""

dist = None
for name in ("kolla-ansible", "kolla_ansible"):
    try:
        dist = metadata.distribution(name)
        break
    except metadata.PackageNotFoundError:
        continue

if dist is not None:
    installed = True
    package_version = dist.version or ""
    for item in dist.files or []:
        if getattr(item, "name", "") != "direct_url.json":
            continue
        direct_url_path = Path(dist.locate_file(item))
        try:
            payload = json.loads(direct_url_path.read_text(encoding="utf-8"))
        except Exception:
            payload = {}
        vcs_info = payload.get("vcs_info") or {}
        requested_revision = vcs_info.get("requested_revision") or ""
        break

try:
    result = subprocess.run(
        ["kolla-ansible", "--version"],
        capture_output=True,
        text=True,
        check=False,
    )
    output = (result.stdout or result.stderr or "").strip()
    if output:
        cli_version = output.splitlines()[0].split()[-1]
except Exception:
    pass

print(json.dumps({
    "installed": "1" if installed else "0",
    "requested_revision": requested_revision,
    "package_version": package_version,
    "cli_version": cli_version,
}))
"""

    env = os.environ.copy()
    env["PATH"] = f"{venv_path / 'bin'}:{env.get('PATH', '')}"
    result = subprocess.run(
        [str(venv_python(venv_path)), "-c", helper],
        check=True,
        text=True,
        capture_output=True,
        env=env,
    )
    return json.loads(result.stdout)


def kolla_matches_requested_version(venv_path: Path, requested_version: str) -> bool:
    state = get_install_state(venv_path)
    if state.get("installed") != "1":
        return False

    desired_ref = f"stable/{requested_version}"
    return any(
        state.get(key, "") == value
        for key, value in (
            ("requested_revision", desired_ref),
            ("requested_revision", requested_version),
            ("package_version", requested_version),
            ("cli_version", requested_version),
        )
    )


def install_kolla_ansible(venv_path: Path, requested_version: str) -> None:
    python_path = str(venv_python(venv_path))
    run([python_path, "-m", "pip", "install", "--upgrade", "pip"])
    run([python_path, "-m", "pip", "install", "ansible-core"])
    run(
        [
            python_path,
            "-m",
            "pip",
            "install",
            "--upgrade",
            "--force-reinstall",
            f"git+https://opendev.org/openstack/kolla-ansible@stable/{requested_version}",
        ]
    )


def copy_tree_if_missing(source_dir: Path, destination_dir: Path) -> None:
    for source_path in sorted(source_dir.rglob("*")):
        relative_path = source_path.relative_to(source_dir)
        target_path = destination_dir / relative_path

        if source_path.is_dir():
            target_path.mkdir(parents=True, exist_ok=True)
            continue

        if not target_path.exists():
            target_path.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(source_path, target_path)


def copy_examples(venv_path: Path) -> None:
    share_root = venv_path / "share" / "kolla-ansible"
    etc_examples_dir = share_root / "etc_examples" / "kolla"
    inventory_source = share_root / "ansible" / "inventory" / "multinode"
    inventory_target = Path("/home/ubuntu/multinode")

    if not etc_examples_dir.is_dir():
        fail(f"Missing example directory: {etc_examples_dir}")
    if not inventory_source.is_file():
        fail(f"Missing inventory file: {inventory_source}")

    destination_dir = Path("/etc/kolla")
    destination_dir.mkdir(parents=True, exist_ok=True)
    inventory_target.parent.mkdir(parents=True, exist_ok=True)

    copy_tree_if_missing(etc_examples_dir, destination_dir)

    if not inventory_target.exists():
        shutil.copy2(inventory_source, inventory_target)
        if run(["id", "ubuntu"], check=False).returncode == 0:
            run(["chown", "ubuntu:ubuntu", str(inventory_target)])


def merge_dicts(existing: dict[str, Any], updates: dict[str, Any]) -> dict[str, Any]:
    for key, value in updates.items():
        if isinstance(value, dict) and isinstance(existing.get(key), dict):
            merge_dicts(existing[key], value)
        else:
            existing[key] = value
    return existing


def update_globals_config(config: dict[str, Any], yaml_module: Any) -> None:
    globals_section = config.get("globals") or {}
    if not isinstance(globals_section, dict):
        fail("globals must be a YAML mapping.")

    globals_path = Path("/etc/kolla/globals.yml")
    globals_path.parent.mkdir(parents=True, exist_ok=True)

    if globals_path.exists():
        with globals_path.open("r", encoding="utf-8") as handle:
            current = yaml_module.safe_load(handle) or {}
        if not isinstance(current, dict):
            fail("Existing globals.yml must be a YAML mapping.")
    else:
        current = {}

    merged = merge_dicts(current, globals_section)
    temp_path = globals_path.with_suffix(".yml.tmp")
    with temp_path.open("w", encoding="utf-8") as handle:
        yaml_module.safe_dump(
            merged,
            handle,
            default_flow_style=False,
            sort_keys=False,
            allow_unicode=True,
            indent=2,
        )
    os.replace(temp_path, globals_path)


def handle_install(config: dict[str, Any]) -> None:
    requested_version = str(config.get("kolla_ansible_version", "")).strip()
    if not requested_version:
        fail("kolla_ansible_version is required for install mode.")

    venv_path = resolve_venv_path(config)
    ensure_virtualenv(venv_path)
    if not kolla_matches_requested_version(venv_path, requested_version):
        install_kolla_ansible(venv_path, requested_version)
    copy_examples(venv_path)


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        description="Install Kolla Ansible or update /etc/kolla/globals.yml from a YAML config.",
    )
    parser.add_argument(
        "mode",
        choices=("install", "update-config"),
        help="install: create/update virtualenv and Kolla Ansible, update-config: only merge globals.yml",
    )
    parser.add_argument(
        "config_file",
        help="Path to the YAML config file.",
    )
    return parser


def main() -> int:
    parser = build_parser()
    args = parser.parse_args()

    config_path = Path(args.config_file).expanduser().resolve()
    if not config_path.is_file():
        fail(f"Config file not found: {config_path}")

    ensure_root()
    yaml_module = ensure_yaml_support()
    config = load_config(config_path, yaml_module)

    if args.mode == "install":
        handle_install(config)
    else:
        update_globals_config(config, yaml_module)

    return 0


if __name__ == "__main__":
    raise SystemExit(main())
