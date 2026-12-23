#!/usr/bin/env python3
"""Exercise the Feature on a Docker host with disposable workspaces."""

from contextlib import ExitStack
import json
import os
from pathlib import Path
import shutil
import subprocess
import tempfile
import uuid


FEATURE = "persistent-project-home"
SOURCE = Path(__file__).resolve().parents[1] / "src" / FEATURE
REFERENCE = os.environ.get("FEATURE_REFERENCE", f"./{FEATURE}")
IMAGE = "mcr.microsoft.com/devcontainers/base:ubuntu"
MARKER = "/home/vscode/.persistent-project-home-test"


def output(*args):
    return subprocess.check_output(args, text=True).strip()


def prepare(folder, compose):
    config = folder / ".devcontainer"
    config.mkdir(parents=True)
    if REFERENCE.startswith("./"):
        shutil.copytree(SOURCE, config / FEATURE)
    settings = {"remoteUser": "vscode"}
    if compose:
        settings.update(dockerComposeFile="compose.yaml", service="dev",
                        workspaceFolder="/workspaces/app", overrideCommand=True)
        (config / "compose.yaml").write_text(
            f"services:\n  dev:\n    image: {IMAGE}\n    volumes:\n      - ..:/workspaces/app\n"
        )
    else:
        settings["image"] = IMAGE
    (config / "devcontainer.json").write_text(json.dumps(settings))


def start(folder, resources):
    result = output("devcontainer", "up", "--workspace-folder", folder,
                    "--additional-features", json.dumps({REFERENCE: {}}),
                    "--remove-existing-container")
    container = json.loads(result)["containerId"]
    resources.callback(remove_container, container)
    return container


def check_mount(container, expected):
    info = json.loads(output("docker", "inspect", container))[0]
    mounts = [m for m in info["Mounts"] if m["Destination"] == "/home/vscode"]
    names = [m["Name"] for m in mounts if m["Type"] == "volume" and m["RW"]]
    if names != [expected]:
        raise RuntimeError(f"Expected {expected}, got {mounts}")
    print(f"Verified writable volume {expected}", flush=True)


def as_user(container, *args):
    return output("docker", "exec", "--user", "vscode", container, *args)


def remove_container(container):
    # The CLI already removed the first generation during the rebuild.
    if output("docker", "ps", "--all", "--quiet", "--filter", f"id={container}"):
        cleanup("rm", "--force", container)


def cleanup(*args):
    subprocess.run(["docker", *args], check=False)


def test(root, compose):
    token = uuid.uuid4().hex[:12]
    existing = output("docker", "volume", "ls", "--format", "{{.Name}}").splitlines()
    with ExitStack() as resources:
        workspaces = []
        for n in (1, 2):
            folder = root / f"Example-{token}-{n}"
            prepare(folder, compose)
            project = f"project{token}{n}"
            # Override any Compose project name inherited from the host.
            os.environ["COMPOSE_PROJECT_NAME"] = project
            prefix = f"{project}_" if compose else ""
            volume = f"{prefix}{folder.name}-home"
            if volume in existing:
                raise RuntimeError(f"Test volume already exists: {volume}")
            resources.callback(cleanup, "volume", "rm", volume)
            if compose:
                resources.callback(cleanup, "network", "rm", f"{project}_default")
            container = start(folder, resources)
            check_mount(container, volume)
            workspaces.append((folder, project, volume, container))
            as_user(container, "test", "!", "-e", MARKER)
            as_user(container, "sh", "-c", 'echo "$1" > "$2"', "sh", folder.name, MARKER)

        for folder, project, volume, old in workspaces:
            os.environ["COMPOSE_PROJECT_NAME"] = project
            container = start(folder, resources)
            if container == old:
                raise RuntimeError(f"Container was not recreated for {folder.name}")
            check_mount(container, volume)
            if as_user(container, "cat", MARKER) != folder.name:
                raise RuntimeError(f"Home did not survive recreation of {folder.name}")


if __name__ == "__main__":
    with tempfile.TemporaryDirectory(dir="/tmp") as directory:
        for use_compose in (False, True):
            test(Path(directory), use_compose)
