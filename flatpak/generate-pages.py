#!/usr/bin/env python3
"""Generate GitHub Pages metadata files for the Sunbird Flatpak repository."""

from __future__ import annotations

import argparse
import base64
import html
import json
import pathlib
import subprocess

APP_ID = "io.github.bruglet.Sunbird"
REMOTE_NAME = "sunbird"
FLATHUB_REPO_URL = "https://dl.flathub.org/repo/flathub.flatpakrepo"


def export_gpg_key(gpg_homedir: pathlib.Path, gpg_id: str, armor: bool) -> bytes:
    cmd = ["gpg", "--homedir", str(gpg_homedir), "--batch"]
    if armor:
        cmd.append("--armor")
    cmd.extend(["--export", gpg_id])
    result = subprocess.run(cmd, check=True, capture_output=True)
    if not result.stdout:
        raise RuntimeError(f"gpg exported empty public key for {gpg_id!r}")
    return result.stdout


def render_index(pages_url: str, pins: dict) -> str:
    discord_version = html.escape(str(pins["discord_version"]))
    sunbird_release = html.escape(str(pins["sunbird_release"]))
    loader_version = html.escape(str(pins["sunbird_loader_version"]))
    published_date = html.escape(str(pins["published_date"]))
    ref_url = html.escape(f"{pages_url}/{APP_ID}.flatpakref")
    repo_url = html.escape(f"{pages_url}/{REMOTE_NAME}.flatpakrepo")
    key_url = html.escape(f"{pages_url}/sunbird.gpg")

    return f"""<!DOCTYPE html>
<html lang="en">
<head>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width, initial-scale=1">
  <title>Sunbird Flatpak Repository</title>
  <style>
    :root {{
      color-scheme: dark light;
      font-family: system-ui, -apple-system, sans-serif;
    }}
    body {{
      max-width: 760px;
      margin: 2.5rem auto;
      padding: 0 1.25rem;
      line-height: 1.55;
    }}
    h1, h2 {{ line-height: 1.25; }}
    .meta {{
      display: grid;
      grid-template-columns: max-content 1fr;
      gap: 0.35rem 1rem;
      padding: 1rem 1.25rem;
      border: 1px solid color-mix(in srgb, currentColor 18%, transparent);
      border-radius: 10px;
      margin: 1.25rem 0;
    }}
    .meta dt {{ font-weight: 600; opacity: 0.8; }}
    .meta dd {{ margin: 0; font-family: ui-monospace, SFMono-Regular, Menlo, monospace; }}
    .actions {{
      display: flex;
      flex-wrap: wrap;
      gap: 0.75rem;
      margin: 1.25rem 0;
    }}
    .actions a {{
      display: inline-block;
      padding: 0.55rem 0.95rem;
      border-radius: 8px;
      border: 1px solid color-mix(in srgb, currentColor 25%, transparent);
      text-decoration: none;
      color: inherit;
      font-weight: 600;
    }}
    pre {{
      padding: 0.85rem 1rem;
      border-radius: 8px;
      background: color-mix(in srgb, currentColor 8%, transparent);
      overflow-x: auto;
    }}
    code {{
      font-family: ui-monospace, SFMono-Regular, Menlo, monospace;
      font-size: 0.92em;
    }}
    footer {{
      margin-top: 2.5rem;
      padding-top: 1rem;
      border-top: 1px solid color-mix(in srgb, currentColor 15%, transparent);
      font-size: 0.92rem;
      opacity: 0.85;
    }}
  </style>
</head>
<body>
  <h1>Sunbird Flatpak Repository</h1>
  <p>
    Unofficial, self-updating GPG-signed Flatpak repository (<code>x86_64</code>)
    for Discord Phoenix with the matching Sunbird plugin runtime preloaded.
    Discord Phoenix is downloaded directly from Discord&rsquo;s CDN at install
    and update time via <code>extra-data</code>.
  </p>

  <dl class="meta">
    <dt>App ID</dt><dd>{APP_ID}</dd>
    <dt>Discord Phoenix</dt><dd>{discord_version}</dd>
    <dt>Sunbird Release</dt><dd>{sunbird_release}</dd>
    <dt>Loader Version</dt><dd>{loader_version}</dd>
    <dt>Published</dt><dd>{published_date}</dd>
  </dl>

  <div class="actions">
    <a href="{ref_url}">Download .flatpakref</a>
    <a href="{repo_url}">Download .flatpakrepo</a>
    <a href="{key_url}">GPG Public Key</a>
  </div>

  <h2>Install (single command)</h2>
  <pre><code>flatpak install --user --from {ref_url}</code></pre>

  <h2>Or add the repository manually</h2>
  <pre><code>flatpak remote-add --user --if-not-exists {REMOTE_NAME} {repo_url}
flatpak install --user {REMOTE_NAME} {APP_ID}</code></pre>

  <h2>Update &amp; safe mode</h2>
  <pre><code># Update Discord Phoenix and Sunbird together
flatpak update

# Launch past the access gate without plugins
flatpak run {APP_ID} --no-runtime</code></pre>

  <footer>
    Fork: <a href="https://github.com/bruglet/sunbird">bruglet/sunbird</a> &middot;
    Upstream: <a href="https://github.com/sunbird-tools/sunbird">sunbird-tools/sunbird</a>
  </footer>
</body>
</html>
"""


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--site-dir", required=True, type=pathlib.Path)
    parser.add_argument("--gpg-homedir", required=True, type=pathlib.Path)
    parser.add_argument("--gpg-id", required=True)
    parser.add_argument("--pins", required=True, type=pathlib.Path)
    parser.add_argument("--pages-url", required=True)
    args = parser.parse_args()

    site_dir = args.site_dir
    pages_url = args.pages_url.rstrip("/")
    repo_url = f"{pages_url}/repo/"
    pins = json.loads(args.pins.read_text(encoding="utf-8"))

    raw_key = export_gpg_key(args.gpg_homedir, args.gpg_id, armor=False)
    armored_key = export_gpg_key(args.gpg_homedir, args.gpg_id, armor=True)
    gpg_key_b64 = base64.b64encode(raw_key).decode("ascii")

    site_dir.mkdir(parents=True, exist_ok=True)
    (site_dir / ".nojekyll").write_text("", encoding="utf-8")
    (site_dir / "sunbird.gpg").write_bytes(armored_key)

    flatpakrepo = (
        "[Flatpak Repo]\n"
        "Title=Sunbird Flatpak Repository\n"
        f"Url={repo_url}\n"
        "Homepage=https://github.com/bruglet/sunbird\n"
        "Comment=Unofficial self-updating Flatpak repository for Discord Phoenix + Sunbird\n"
        "Description=Installs Discord Phoenix (fetched directly from Discord CDN via extra-data) with the matching Sunbird plugin runtime preloaded.\n"
        f"GPGKey={gpg_key_b64}\n"
    )
    (site_dir / f"{REMOTE_NAME}.flatpakrepo").write_text(flatpakrepo, encoding="utf-8")

    flatpakref = (
        "[Flatpak Ref]\n"
        "Title=Discord\n"
        f"Name={APP_ID}\n"
        "Branch=stable\n"
        f"Url={repo_url}\n"
        "IsRuntime=false\n"
        f"SuggestRemoteName={REMOTE_NAME}\n"
        f"RuntimeRepo={FLATHUB_REPO_URL}\n"
        f"GPGKey={gpg_key_b64}\n"
    )
    (site_dir / f"{APP_ID}.flatpakref").write_text(flatpakref, encoding="utf-8")

    (site_dir / "index.html").write_text(render_index(pages_url, pins), encoding="utf-8")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
