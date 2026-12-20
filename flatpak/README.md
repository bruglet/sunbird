# Sunbird Flatpak (`io.github.bruglet.Sunbird`)

Unofficial, self-updating `x86_64` Flatpak packaging for Discord Phoenix with
the matching Sunbird plugin runtime (`libphoenix.so`) preloaded.

Discord Phoenix is proprietary software and is not stored in this repository or
served from GitHub Pages. The manifest uses Flatpak `extra-data` so each user's
machine downloads the pinned `.distro` package directly from Discord's CDN and
verifies its SHA-256 checksum during installation and updates.

## Install

Install directly from the `.flatpakref`:

```sh
flatpak install --user --from https://bruglet.github.io/sunbird/io.github.bruglet.Sunbird.flatpakref
```

Or add the repository first:

```sh
flatpak remote-add --user --if-not-exists sunbird https://bruglet.github.io/sunbird/sunbird.flatpakrepo
flatpak install --user sunbird io.github.bruglet.Sunbird
```

## Update

Flatpak owns both Discord Phoenix and `libphoenix.so` updates together:

```sh
flatpak update
```

## Safe Mode

To launch Discord Phoenix past the access gate without plugins:

```sh
flatpak run io.github.bruglet.Sunbird --no-runtime
```

## Automation

All downstream packaging files live under `flatpak/` and dedicated workflows
under `.github/workflows/`, leaving upstream files untouched:

- **`.github/workflows/flatpak.yml`** runs every 6 hours (and on pushes to
  `flatpak/` or manual dispatch):
  1. Runs `flatpak/update-pins.py` against the latest stable
     `sunbird-tools/sunbird` release and its `web/discord.json` (honoring
     `discord_loaders` if a Discord build maps to an older loader release).
  2. Commits pin updates back to `main` when changed.
  3. Builds `io.github.bruglet.Sunbird` inside
     `ghcr.io/flathub-infra/flatpak-github-actions:gnome-51`, signs the OSTree
     repo with the repository's GPG key (`FLATPAK_GPG_KEY`, `FLATPAK_GPG_ID`),
     generates `.flatpakrepo`, `.flatpakref`, `sunbird.gpg`, and `index.html`,
     verifies the built artifacts and signature, and deploys to GitHub Pages.
- **`.github/workflows/sync-upstream.yml`** runs every 6 hours (and on manual
  dispatch) to merge `sunbird-tools/sunbird` `main` into `bruglet/sunbird`
  `main`. On merge conflicts or push rejections (for example, when upstream
  modifies `.github/workflows/*` and no PAT is configured), it opens or updates
  an issue titled `Upstream sync needs attention`.

### Optional `UPSTREAM_SYNC_TOKEN`

GitHub's default `GITHUB_TOKEN` cannot push commits that modify files under
`.github/workflows/`. If upstream updates its workflow files, the sync job will
open an issue with manual merge commands. To let the bot push workflow updates
automatically, create a fine-grained or classic PAT with `contents: write` and
`workflows: write` (`workflow` scope on classic tokens) for `bruglet/sunbird`
and store it as the `UPSTREAM_SYNC_TOKEN` repository secret.
