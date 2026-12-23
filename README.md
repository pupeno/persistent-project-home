# Persistent Project Home

Keep `/home/vscode` across dev container rebuilds. Open a folder called `my-app` and the Feature mounts a named Docker volume called `my-app-home`. Docker Compose adds its project prefix, for example `demo_my-app-home`.

## Use in VS Code

For a private package, first [sign in to ghcr.io](https://docs.github.com/en/packages/working-with-a-github-packages-registry/working-with-the-container-registry#authenticating-to-the-container-registry) on the Docker host with a classic personal access token with `read:packages`. Use an account with read access to the package. Public packages allow anonymous pulls.

Merge this entry into your local VS Code **User Settings (JSON)** to apply it to your dev containers. Remove any other Feature that mounts the same home.

```json
{
    "dev.containers.defaultFeatures": {
        "ghcr.io/pupeno/persistent-project-home/persistent-project-home:1": {}
    }
}
```

Run **Dev Containers: Rebuild Container**. To try the Feature in just one project, put the same package entry under `features` in its `devcontainer.json` instead.

## How the volume is chosen

- The Feature targets Linux containers whose development user has a home at `/home/vscode`. It does not detect other home paths.
- The Dev Container CLI expands `${localWorkspaceFolderBasename}-home` from the folder you open. Use a folder name starting with a letter or digit and containing only letters, digits, dots, underscores and hyphens.
- **Use unique folder names on each Docker host.** Two folders called `app` can share `app-home`, even if their parent folders differ. A second checkout or worktree needs a distinct folder name. Anyone with access to that volume can read its contents, including credentials.
- Renaming the folder or changing the Compose project name can select a different volume. Reopening an existing name reuses its volume. Check the actual mount before deleting any volume.
- A fresh volume gets the image's initial home contents. The Feature does not migrate data from a previous home. An existing volume hides later changes to the image's home directory.
- Avoid competing mounts at `/home/vscode`. If a project already manages its own home, check the resolved mount before relying on this Feature.

## Development

The integration test creates two workspaces for each of Docker and Docker Compose, writes a different marker as `vscode` in each home, then recreates the containers and verifies each mount and marker. Run it from the repository root on a host with Docker, Docker Compose v2, Python 3 and Node.js with npm.

### Once per environment

```bash
npm install --global @devcontainers/cli@0.93.0
```

### Repeatable work

```bash
./test/homes.py
```

To test the registry package, authenticate first if it is private.

```bash
FEATURE_REFERENCE=ghcr.io/pupeno/persistent-project-home/persistent-project-home:1 ./test/homes.py
```

## Release

Update the version in [devcontainer-feature.json](src/persistent-project-home/devcontainer-feature.json) and merge it into `main`. In [Actions](https://github.com/pupeno/persistent-project-home/actions/workflows/feature.yml), select **Run workflow**, choose `main` and enable publishing. The workflow tests the local Feature, publishes it to GitHub Container Registry using the workflow token, then installs that exact version on a fresh runner and repeats the tests. Pushes and pull requests only run checks.

Package visibility is managed separately in GitHub Packages. The workflow does not change visibility.
