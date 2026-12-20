#!/usr/bin/env python3
"""Update pinned Discord Phoenix and Sunbird versions for the x86_64 Flatpak."""

from __future__ import annotations

import base64
import html
import json
import os
import pathlib
import re
import sys
import urllib.error
import urllib.parse
import urllib.request
import hashlib
import zlib

REPO = "sunbird-tools/sunbird"
API_BASE = f"https://api.github.com/repos/{REPO}"
FALLBACK_DISCORD_JSON = "https://assets.sunbird.tools/discord.json"
FLATPAK_DIR = pathlib.Path(__file__).resolve().parent
PINS_PATH = FLATPAK_DIR / "pins.json"
VERSION_PATH = FLATPAK_DIR / "discord-version"
MANIFEST_PATH = FLATPAK_DIR / "io.github.bruglet.Sunbird.yml"
METAINFO_PATH = FLATPAK_DIR / "io.github.bruglet.Sunbird.metainfo.xml"

HEX64_RE = re.compile(r"^[0-9a-f]{64}$")
VERSION_RE = re.compile(r"^[0-9]+(?:\.[0-9]+)+$")
MAX_RELEASES = 20

EXTRA_DATA_RE = re.compile(
    r"([ \t]*# BEGIN: auto-updated discord-phoenix extra-data\n)"
    r".*?"
    r"([ \t]*# END: auto-updated discord-phoenix extra-data)",
    re.DOTALL,
)
LOADER_RE = re.compile(
    r"([ \t]*# BEGIN: auto-updated libphoenix loader\n)"
    r".*?"
    r"([ \t]*# END: auto-updated libphoenix loader)",
    re.DOTALL,
)
RELEASES_RE = re.compile(r"(<releases>\n)(.*?)([ \t]*</releases>)", re.DOTALL)
RELEASE_ITEM_RE = re.compile(r"[ \t]*<release\b[^>]*>.*?</release>\n?", re.DOTALL)


def github_headers() -> dict[str, str]:
    headers = {
        "Accept": "application/vnd.github+json",
        "User-Agent": "sunbird-flatpak-updater",
    }
    token = os.environ.get("GITHUB_TOKEN") or os.environ.get("GH_TOKEN")
    if token:
        headers["Authorization"] = f"Bearer {token}"
    return headers


def fetch_bytes(url: str, headers: dict[str, str] | None = None) -> bytes:
    req = urllib.request.Request(url, headers=headers or {"User-Agent": "sunbird-flatpak-updater"})
    with urllib.request.urlopen(req, timeout=60) as resp:
        return resp.read()


def fetch_json(url: str, headers: dict[str, str] | None = None) -> dict:
    return json.loads(fetch_bytes(url, headers).decode("utf-8"))


def find_asset(release: dict, name: str) -> dict:
    for asset in release.get("assets", []):
        if asset.get("name") == name:
            return asset
    raise RuntimeError(f"Release {release.get('tag_name')} has no asset named {name!r}")


def validate_discord_entry(entry: dict) -> tuple[str, str, str, int]:
    version = str(entry["version"])
    url = str(entry["url"])
    sha256 = str(entry["sha256"]).lower()
    size = entry["size"]

    if not VERSION_RE.match(version):
        raise RuntimeError(f"Invalid Discord version: {version!r}")

    parsed = urllib.parse.urlparse(url)
    host = parsed.hostname or ""
    if (
        parsed.scheme != "https"
        or not host.endswith(".dl2.discordapp.net")
        or not parsed.path.startswith("/distro/phoenix/")
    ):
        raise RuntimeError(f"Unexpected Discord CDN URL: {url!r}")

    if not HEX64_RE.match(sha256):
        raise RuntimeError(f"Invalid Discord SHA-256: {sha256!r}")

    if not isinstance(size, int) or isinstance(size, bool) or size <= 0:
        raise RuntimeError(f"Invalid Discord size: {size!r}")

    return version, url, sha256, size


def fetch_discord_json(tag: str, headers: dict[str, str]) -> dict:
    encoded_tag = urllib.parse.quote(tag, safe="")
    url = f"{API_BASE}/contents/web/discord.json?ref={encoded_tag}"
    try:
        payload = fetch_json(url, headers)
        content = base64.b64decode(payload["content"]).decode("utf-8")
        return json.loads(content)
    except (urllib.error.URLError, KeyError, ValueError) as exc:
        print(f"warning: failed to read web/discord.json at {tag} ({exc}); falling back to {FALLBACK_DISCORD_JSON}", file=sys.stderr)
        return fetch_json(FALLBACK_DISCORD_JSON)


def asset_sha256(asset: dict, expected_crc: int | None) -> str:
    digest = asset.get("digest")
    if isinstance(digest, str) and digest.startswith("sha256:"):
        sha256 = digest.removeprefix("sha256:").lower()
        if HEX64_RE.match(sha256):
            return sha256
    data = fetch_bytes(asset["browser_download_url"])
    if expected_crc is not None:
        actual_crc = zlib.crc32(data) & 0xFFFFFFFF
        if actual_crc != expected_crc:
            raise RuntimeError(
                f"CRC-32 mismatch for {asset['name']}: expected {expected_crc}, got {actual_crc}"
            )
    return hashlib.sha256(data).hexdigest()


def resolve_pins() -> dict:
    headers = github_headers()
    latest = fetch_json(f"{API_BASE}/releases/latest", headers)
    tag = str(latest.get("tag_name", ""))
    if not tag.startswith("v") or latest.get("draft") or latest.get("prerelease"):
        raise RuntimeError(f"Unexpected latest release metadata: tag={tag!r}, draft={latest.get('draft')}, prerelease={latest.get('prerelease')}")

    version_asset = find_asset(latest, "version.json")
    version_json = fetch_json(version_asset["browser_download_url"])
    discord_json = fetch_discord_json(tag, headers)

    distros = discord_json.get("distros")
    if not isinstance(distros, dict) or "linux-x86_64" not in distros:
        raise RuntimeError("discord.json is missing distros['linux-x86_64']")

    discord_version, discord_url, discord_sha256, discord_size = validate_discord_entry(
        distros["linux-x86_64"]
    )

    mapped = version_json.get("discord_loaders", {}).get(discord_version)
    if isinstance(mapped, dict) and mapped.get("release"):
        sunbird_release = str(mapped["release"])
        sunbird_loader_version = str(mapped["version"])
        expected_crc = mapped.get("crcs", {}).get("linux-x86_64")
        loader_release = fetch_json(
            f"{API_BASE}/releases/tags/{urllib.parse.quote(sunbird_release, safe='')}",
            headers,
        )
    else:
        sunbird_release = tag
        sunbird_loader_version = str(version_json["loader"])
        expected_crc = version_json.get("loader_crcs", {}).get("libphoenix-linux-x86_64.so")
        loader_release = latest

    loader_asset = find_asset(loader_release, "libphoenix-linux-x86_64.so")
    loader_url = str(loader_asset["browser_download_url"])
    loader_sha256 = asset_sha256(
        loader_asset, expected_crc if isinstance(expected_crc, int) else None
    )

    published_at = str(latest.get("published_at", ""))
    if not re.match(r"^\d{4}-\d{2}-\d{2}", published_at):
        raise RuntimeError(f"Invalid release published_at: {published_at!r}")
    published_date = published_at[:10]

    return {
        "discord_version": discord_version,
        "discord_url": discord_url,
        "discord_sha256": discord_sha256,
        "discord_size": discord_size,
        "sunbird_release": sunbird_release,
        "sunbird_loader_version": sunbird_loader_version,
        "sunbird_loader_url": loader_url,
        "sunbird_loader_sha256": loader_sha256,
        "published_date": published_date,
    }


def render_manifest(text: str, pins: dict) -> str:
    extra_block = (
        "      - type: extra-data\n"
        "        filename: discord-phoenix.distro\n"
        "        only-arches:\n"
        "          - x86_64\n"
        f"        url: {pins['discord_url']}\n"
        f"        sha256: {pins['discord_sha256']}\n"
        f"        size: {pins['discord_size']}\n"
    )
    loader_block = (
        "      - type: file\n"
        "        dest-filename: libphoenix.so\n"
        "        only-arches:\n"
        "          - x86_64\n"
        f"        url: {pins['sunbird_loader_url']}\n"
        f"        sha256: {pins['sunbird_loader_sha256']}\n"
    )

    text, count_extra = EXTRA_DATA_RE.subn(
        lambda m: f"{m.group(1)}{extra_block}{m.group(2)}", text, count=1
    )
    if count_extra != 1:
        raise RuntimeError("Missing auto-updated discord-phoenix extra-data markers in manifest")

    text, count_loader = LOADER_RE.subn(
        lambda m: f"{m.group(1)}{loader_block}{m.group(2)}", text, count=1
    )
    if count_loader != 1:
        raise RuntimeError("Missing auto-updated libphoenix loader markers in manifest")

    return text


def render_metainfo(text: str, pins: dict) -> str:
    match = RELEASES_RE.search(text)
    if not match:
        raise RuntimeError("Missing <releases> block in metainfo.xml")

    rel_version = f"{pins['discord_version']}+{pins['sunbird_release']}"
    body = match.group(2)
    items = RELEASE_ITEM_RE.findall(body)
    marker = f'version="{html.escape(rel_version, quote=True)}"'
    if any(marker in item for item in items):
        return text

    new_item = (
        f'    <release version="{html.escape(rel_version, quote=True)}" '
        f'date="{html.escape(pins["published_date"], quote=True)}">\n'
        "      <description>\n"
        f"        <p>Discord Phoenix {html.escape(pins['discord_version'])} with Sunbird "
        f"{html.escape(pins['sunbird_release'])} "
        f"({html.escape(pins['sunbird_loader_version'])}).</p>\n"
        "      </description>\n"
        "    </release>\n"
    )
    updated_items = [new_item, *items[: MAX_RELEASES - 1]]
    new_body = "".join(updated_items)
    return text[: match.start(2)] + new_body + text[match.end(2) :]


def write_if_changed(path: pathlib.Path, content: str) -> bool:
    existing = path.read_text(encoding="utf-8") if path.exists() else None
    if existing == content:
        return False
    path.write_text(content, encoding="utf-8")
    return True


def write_outputs(changed: bool, pins: dict) -> None:
    output_path = os.environ.get("GITHUB_OUTPUT")
    if not output_path:
        return
    with open(output_path, "a", encoding="utf-8") as fh:
        fh.write(f"changed={'true' if changed else 'false'}\n")
        fh.write(f"discord_version={pins['discord_version']}\n")
        fh.write(f"sunbird_release={pins['sunbird_release']}\n")
        fh.write(f"sunbird_loader_version={pins['sunbird_loader_version']}\n")


def main() -> int:
    pins = resolve_pins()
    pins_text = json.dumps(pins, indent=2) + "\n"
    version_text = pins["discord_version"] + "\n"
    manifest_text = render_manifest(MANIFEST_PATH.read_text(encoding="utf-8"), pins)
    metainfo_text = render_metainfo(METAINFO_PATH.read_text(encoding="utf-8"), pins)

    changed = any(
        [
            write_if_changed(PINS_PATH, pins_text),
            write_if_changed(VERSION_PATH, version_text),
            write_if_changed(MANIFEST_PATH, manifest_text),
            write_if_changed(METAINFO_PATH, metainfo_text),
        ]
    )

    write_outputs(changed, pins)
    status = "updated" if changed else "up to date"
    print(
        f"flatpak pins {status}: Discord {pins['discord_version']} / "
        f"Sunbird {pins['sunbird_release']} ({pins['sunbird_loader_version']})"
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
