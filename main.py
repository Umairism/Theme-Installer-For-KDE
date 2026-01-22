#!/usr/bin/env python3
"""
Single-file KDE Theme Auto-Installer for Fedora KDE

Implements a subset of the specification in construction.md:
- download (KDE Store, direct URL, local file)
- verify and securely extract archives
- detect supported theme types (user-level)
- install into user-level KDE directories
- optional apply using KDE utilities when requested

Security: no system writes, no symlink extraction, no path traversal, SSL enforced.
Exit codes: 0 success, 1 input, 2 network, 3 archive, 4 install
"""

from __future__ import annotations

import argparse
import hashlib
import io
import json
import os
import re
import urllib.parse
import shutil
import subprocess
import sys
import tarfile
import tempfile
import zipfile
from pathlib import Path
from typing import Optional, Tuple

import requests

HOME = Path.home()

EXIT_SUCCESS = 0
EXIT_INPUT = 1
EXIT_NETWORK = 2
EXIT_ARCHIVE = 3
EXIT_INSTALL = 4

# Extraction limits to avoid resource exhaustion
MAX_FILES = 10000
MAX_TOTAL_SIZE = 2_000_000_000  # 2 GiB


def log(msg: str, verbose: bool = False):
    if verbose:
        print(msg)


def fatal(msg: str, code: int = 1):
    print(f"Error: {msg}", file=sys.stderr)
    sys.exit(code)


def is_url(s: str) -> bool:
    return s.startswith("http://") or s.startswith("https://")


def fetch_kde_store_download(html: str) -> Optional[str]:
    # Look for links to archives on the page
    # Prefer anchors that end with common archive extensions
    exts = [r"\.zip", r"\.tar\.gz", r"\.tar\.xz", r"\.tar", r"\.tgz"]
    pattern = re.compile(r'href\s*=\s*"([^"]+)"', re.IGNORECASE)
    candidates = []
    for m in pattern.finditer(html):
        href = m.group(1)
        for e in exts:
            if re.search(e + r"($|\?)", href):
                candidates.append(href)
    if not candidates:
        return None
    # Return first absolute URL or make absolute relative to store.kde.org
    for href in candidates:
        if href.startswith("http://") or href.startswith("https://"):
            return href
    # relative path
    for href in candidates:
        return "https://store.kde.org" + href
    return None


def find_archive_link(html: str, base_url: str = "") -> Optional[str]:
    """Find a direct archive link in HTML. If none found, return a promising
    candidate that can be probed by the caller.
    """
    exts = [r"\.zip", r"\.tar\.gz", r"\.tar\.xz", r"\.tar", r"\.tgz"]
    pattern = re.compile(r'href\s*=\s*"([^"]+)"', re.IGNORECASE)
    candidates = []
    fuzzy = []
    for m in pattern.finditer(html):
        href = m.group(1)
        # skip javascript and mailto
        if href.startswith("javascript:") or href.startswith("mailto:"):
            continue
        # absolute or relative
        full = urllib.parse.urljoin(base_url, href)
        for e in exts:
            if re.search(e + r"($|\?)", href):
                return full
        # fuzzy match for download endpoints
        if any(k in href.lower() for k in ("download", "files", "attachment", "dl")):
            fuzzy.append(full)
        candidates.append(full)

    # As a fallback, probe fuzzy candidates to see if they redirect to archives
    for url in fuzzy:
        try:
            r = requests.head(url, allow_redirects=True, timeout=15)
            ct = (r.headers.get("content-type") or "").lower()
            if any(x in ct for x in ("zip", "tar", "octet-stream")):
                return r.url
        except Exception:
            continue

    return None


def download_to_temp(url: str, verbose: bool = False) -> Path:
    try:
        with requests.get(url, stream=True, timeout=30) as r:
            r.raise_for_status()
            content_type = r.headers.get("content-type", "")
            suffix = None
            if "zip" in content_type:
                suffix = ".zip"
            elif "x-tar" in content_type or "tar" in content_type:
                suffix = ".tar"
            # fallback: guess from url
            if suffix is None:
                m = re.search(r"(\.tar\.xz|\.tar\.gz|\.tar|\.zip|\.tgz)$", url)
                suffix = m.group(1) if m else ""
            fd, tmp = tempfile.mkstemp(suffix=suffix)
            os.close(fd)
            tmp_path = Path(tmp)
            with tmp_path.open("wb") as f:
                for chunk in r.iter_content(chunk_size=8192):
                    if chunk:
                        f.write(chunk)
            log(f"Downloaded {url} -> {tmp_path}", verbose)
            return tmp_path
    except requests.RequestException as e:
        fatal(f"Network error while downloading: {e}", EXIT_NETWORK)


def is_github_url(url: str) -> bool:
    return "github.com" in url and ("/tree/" in url or url.endswith(".git") or re.match(r"https?://github\.com/[^/]+/[^/]+/?$", url))


def download_github_repo(url: str, verbose: bool = False) -> Path:
    # Extract owner and repo from GitHub URL
    # Handles: https://github.com/owner/repo, https://github.com/owner/repo.git, https://github.com/owner/repo/tree/branch
    match = re.match(r"https?://github\.com/([^/]+)/([^/]+?)(?:\.git)?(?:/.*)?$", url)
    if not match:
        fatal(f"Invalid GitHub URL: {url}", EXIT_INPUT)
    
    owner, repo = match.groups()
    
    # Try downloading as zip first (no git dependency needed)
    log(f"Downloading GitHub repository {owner}/{repo}...", verbose)
    
    # Use wget/curl as fallback since requests might have issues with large files
    tmp_zip = Path(tempfile.mktemp(suffix=".zip", prefix="github-"))
    
    for branch in ["master", "main"]:
        zip_url = f"https://github.com/{owner}/{repo}/archive/refs/heads/{branch}.zip"
        log(f"Trying branch '{branch}'...", verbose)
        
        # Try with wget first, then curl, then requests
        try:
            result = subprocess.run(["wget", "-q", "-O", str(tmp_zip), zip_url], 
                                  timeout=120, capture_output=True)
            if result.returncode == 0 and tmp_zip.exists() and tmp_zip.stat().st_size > 0:
                log(f"Downloaded via wget", verbose)
                return tmp_zip
        except (subprocess.TimeoutExpired, FileNotFoundError):
            pass
        
        try:
            result = subprocess.run(["curl", "-sL", "-o", str(tmp_zip), zip_url],
                                  timeout=120, capture_output=True)
            if result.returncode == 0 and tmp_zip.exists() and tmp_zip.stat().st_size > 0:
                log(f"Downloaded via curl", verbose)
                return tmp_zip
        except (subprocess.TimeoutExpired, FileNotFoundError):
            pass
        
        try:
            return download_to_temp(zip_url, verbose)
        except Exception:
            pass
    
    # Fallback to git clone if available
    log(f"Zip download failed, attempting git clone...", verbose)
    try:
        tmpdir = Path(tempfile.mkdtemp(prefix="github-repo-"))
        subprocess.run(["git", "clone", "--depth=1", f"https://github.com/{owner}/{repo}.git", str(tmpdir)],
                     check=True, capture_output=True, timeout=120)
        # Create a zip of the cloned repo
        tmp_zip = Path(tempfile.mktemp(suffix=".zip"))
        shutil.make_archive(str(tmp_zip.with_suffix('')), 'zip', tmpdir)
        shutil.rmtree(tmpdir)
        return tmp_zip
    except (subprocess.CalledProcessError, subprocess.TimeoutExpired, FileNotFoundError) as e:
        fatal(f"Failed to download GitHub repository: {e}", EXIT_NETWORK)


def resolve_source(source: str, verbose: bool = False) -> Path:
    p = Path(source)
    if p.exists() and p.is_file():
        log(f"Using local file {p}", verbose)
        return p
    if not is_url(source):
        fatal("Source must be a file path or http/https URL", EXIT_INPUT)

    # Check if it's a GitHub repository URL
    if is_github_url(source):
        return download_github_repo(source, verbose)

    # For URLs: do a lightweight probe of content-type. If HTML, parse and
    # look for an archive link; otherwise treat as direct archive URL.
    try:
        r = requests.get(source, timeout=20, stream=True)
        r.raise_for_status()
    except requests.RequestException as e:
        fatal(f"Network error fetching URL: {e}", EXIT_NETWORK)

    content_type = (r.headers.get("content-type") or "").lower()
    # If it's HTML (KDE store, Pling or similar), parse for archive links
    if "text/html" in content_type or "store.kde.org" in source or "pling.com" in source:
        try:
            html = r.text
        finally:
            r.close()
        dl = find_archive_link(html, source)
        if not dl:
            fatal("Could not find an archive link on the provided page", EXIT_INPUT)
        return download_to_temp(dl, verbose)

    # If content-type looks like an archive, or the URL ends with an archive extension,
    # download directly.
    if any(x in content_type for x in ("zip", "tar", "application/octet-stream")) or re.search(r"(\.tar\.xz|\.tar\.gz|\.tar|\.zip|\.tgz)$", source):
        try:
            r.close()
        except Exception:
            pass
        return download_to_temp(source, verbose)

    # Otherwise, try to read as HTML and parse for an archive link
    try:
        html = r.text
    finally:
        r.close()
    dl = find_archive_link(html, source)
    if dl:
        return download_to_temp(dl, verbose)
    fatal("Unable to resolve URL to an archive", EXIT_INPUT)


def safe_extract_tar(tar: tarfile.TarFile, path: Path, verbose: bool = False):
    total = 0
    count = 0
    for member in tar.getmembers():
        name = member.name
        if name.startswith("/"):
            fatal("Archive contains absolute path entries; aborting", EXIT_ARCHIVE)
        if ".." in Path(name).parts:
            fatal("Archive contains path traversal entries; aborting", EXIT_ARCHIVE)
        if member.islnk() or member.issym():
            fatal("Archive contains symlinks; aborting", EXIT_ARCHIVE)
        dest = path.joinpath(name)
        if not str(dest.resolve()).startswith(str(path.resolve())):
            fatal("Archive would extract outside target; aborting", EXIT_ARCHIVE)
        # accumulate size/count
        try:
            size = member.size or 0
        except Exception:
            size = 0
        total += size
        count += 1
        if count > MAX_FILES:
            fatal("Archive contains too many files; aborting", EXIT_ARCHIVE)
        if total > MAX_TOTAL_SIZE:
            fatal("Archive total size exceeds limit; aborting", EXIT_ARCHIVE)
    tar.extractall(path=path)
    log(f"Extracted tar to {path}", verbose)


def safe_extract_zip(z: zipfile.ZipFile, path: Path, verbose: bool = False):
    total = 0
    count = 0
    for info in z.infolist():
        name = info.filename
        if name.startswith("/"):
            fatal("Archive contains absolute path entries; aborting", EXIT_ARCHIVE)
        if ".." in Path(name).parts:
            fatal("Archive contains path traversal entries; aborting", EXIT_ARCHIVE)
        # accumulate
        try:
            size = info.file_size or 0
        except Exception:
            size = 0
        total += size
        count += 1
        if count > MAX_FILES:
            fatal("Archive contains too many files; aborting", EXIT_ARCHIVE)
        if total > MAX_TOTAL_SIZE:
            fatal("Archive total size exceeds limit; aborting", EXIT_ARCHIVE)
    z.extractall(path=path)
    log(f"Extracted zip to {path}", verbose)


def extract_archive(archive: Path, verbose: bool = False) -> Path:
    tmpdir = Path(tempfile.mkdtemp(prefix="kde-theme-"))
    try:
        if tarfile.is_tarfile(str(archive)):
            with tarfile.open(str(archive)) as tar:
                safe_extract_tar(tar, tmpdir, verbose)
        elif zipfile.is_zipfile(str(archive)):
            with zipfile.ZipFile(str(archive)) as z:
                safe_extract_zip(z, tmpdir, verbose)
        else:
            fatal("Unsupported or corrupted archive", EXIT_ARCHIVE)
    except (tarfile.TarError, zipfile.BadZipFile) as e:
        fatal(f"Archive error: {e}", EXIT_ARCHIVE)
    return tmpdir


def detect_theme_type(staging: Path) -> Tuple[Optional[str], Optional[str]]:
    # Walk for markers and attempt to determine a sensible theme name
    def name_from_desktop_file(p: Path) -> Optional[str]:
        try:
            for line in p.read_text(errors="ignore").splitlines():
                if line.strip().startswith("Name="):
                    return line.split("=", 1)[1].strip() or None
        except Exception:
            return None
        return None
    
    def plugin_name_from_desktop_file(p: Path) -> Optional[str]:
        try:
            for line in p.read_text(errors="ignore").splitlines():
                if line.strip().startswith("X-KDE-PluginInfo-Name="):
                    return line.split("=", 1)[1].strip() or None
        except Exception:
            return None
        return None

    def name_from_json(p: Path) -> Optional[str]:
        try:
            j = json.loads(p.read_text(errors="ignore"))
            for k in ("name", "Name", "NameRaw"):
                if k in j and isinstance(j[k], str):
                    return j[k]
        except Exception:
            return None
        return None

    # Check for Global Theme (Look-and-Feel) first - check metadata.desktop for the category
    for p in staging.rglob("metadata.desktop"):
        try:
            content = p.read_text(errors="ignore")
            # Check if it's a Look and Feel theme
            if "X-KDE-PluginInfo-Category=Plasma Look And Feel" in content or \
               "X-KDE-ServiceTypes=Plasma/LookAndFeel" in content:
                # Use plugin name (directory name) for look-and-feel themes
                nm = plugin_name_from_desktop_file(p) or p.parent.name
                return "look-and-feel", nm
        except Exception:
            pass

    # Look-and-feel or splash from metadata.json
    for p in staging.rglob("metadata.json"):
        nm = name_from_json(p) or p.parent.name
        parent_children = [x.name for x in p.parent.iterdir() if x.exists()]
        if any("splash" in x for x in parent_children):
            return "splash", nm
        if "contents" in parent_children:
            return "look-and-feel", nm

    # Plasma theme (desktop theme) - check after look-and-feel
    for p in staging.rglob("metadata.desktop"):
        nm = name_from_desktop_file(p) or p.parent.name
        return "plasma-theme", nm

    # Icons
    for p in staging.rglob("index.theme"):
        nm = name_from_desktop_file(p) or p.parent.name
        return "icons", nm

    # Colors
    for p in staging.rglob("*.colors"):
        return "colors", p.stem

    # Cursors
    for p in staging.rglob("cursor.theme"):
        nm = name_from_desktop_file(p) or p.parent.name
        return "cursors", nm

    # Detect SDDM theme (system-level) but we do not install
    for p in staging.rglob("theme.conf"):
        return "sddm", p.parent.name

    # GTK theme - look for gtk.css or gtk-3.0/gtk.css
    for p in staging.rglob("gtk.css"):
        # Check if this is part of a GTK theme structure
        if "gtk-3.0" in str(p) or "gtk-4.0" in str(p):
            # Find the theme root (usually parent of gtk-3.0 or gtk-4.0)
            theme_root = p.parent.parent
            if theme_root.name in ["gtk-3.0", "gtk-4.0"]:
                theme_root = theme_root.parent
            return "gtk-theme", theme_root.name

    # Fallback: if a single top-level directory exists, use it as name
    subdirs = [d for d in staging.iterdir() if d.is_dir()]
    if len(subdirs) == 1:
        return None, subdirs[0].name

    return None, None


def install_to_user(staging: Path, theme_type: str, name: str, force: bool, dry_run: bool, verbose: bool) -> Path:
    mapping = {
        "plasma-theme": HOME / ".local/share/plasma/desktoptheme" / name,
        "look-and-feel": HOME / ".local/share/plasma/look-and-feel" / name,
        "icons": HOME / ".local/share/icons" / name,
        "colors": HOME / ".local/share/color-schemes" / name,
        "cursors": HOME / ".icons" / name,
        "splash": HOME / ".local/share/plasma/splashscreens" / name,
        "gtk-theme": HOME / ".themes" / name,
    }
    if theme_type not in mapping:
        fatal("Unsupported theme type for user install", EXIT_INSTALL)
    target = mapping[theme_type]
    if target.exists():
        if not force:
            fatal(f"Target {target} exists; use --force to overwrite", EXIT_INSTALL)
        if not dry_run:
            if target.is_dir():
                shutil.rmtree(target)
            else:
                target.unlink()
    if dry_run:
        log(f"[dry-run] Would copy {staging} -> {target}", verbose)
        return target

    target.parent.mkdir(parents=True, exist_ok=True)
    # Determine the directory inside staging to copy: prefer a top-level folder matching name
    candidate = None
    for child in staging.iterdir():
        if child.is_dir() and child.name == name:
            candidate = child
            break
    if candidate is None:
        subdirs = [d for d in staging.iterdir() if d.is_dir() and d.name != '__MACOSX']
        candidate = subdirs[0] if len(subdirs) == 1 else staging

    # Copy tree
    shutil.copytree(candidate, target, dirs_exist_ok=True)
    log(f"Installed {theme_type} '{name}' -> {target}", verbose)
    return target


def apply_theme(theme_type: str, name: str, verbose: bool, dry_run: bool) -> None:
    # Note: new optional reload behavior can be requested by passing
    # a truthy `reload_plasma` via the new parameter added below by callers.
    if dry_run:
        log(f"[dry-run] Would apply {theme_type} {name}", verbose)
        return
    if theme_type in ("look-and-feel", "plasma-theme"):
        # lookandfeeltool accepts package id or path; we attempt to call with name
        cmd = ["lookandfeeltool", "-a", name]
    elif theme_type == "colors":
        cmd = ["plasma-apply-colorscheme", name]
    elif theme_type == "icons":
        cmd = ["kwriteconfig5", "--file", "kdeglobals", "--group", "Icons", "--key", "Theme", name]
    elif theme_type == "gtk-theme":
        # Apply GTK theme by editing settings.ini files
        apply_gtk_theme(name, verbose, dry_run)
        return
    else:
        log(f"Apply not supported for {theme_type}", verbose)
        return

    try:
        subprocess.run(cmd, check=True)
        log(f"Applied {theme_type} {name}", verbose)
    except FileNotFoundError:
        log(f"Apply command not found: {cmd[0]}", True)
    except subprocess.CalledProcessError as e:
        log(f"Apply command failed: {e}", True)


def apply_gtk_theme(name: str, verbose: bool, dry_run: bool) -> None:
    """Apply GTK theme by updating settings.ini files."""
    gtk_configs = [
        HOME / ".config/gtk-3.0/settings.ini",
        HOME / ".config/gtk-4.0/settings.ini",
    ]
    
    for config_path in gtk_configs:
        if dry_run:
            log(f"[dry-run] Would set GTK theme in {config_path}", verbose)
            continue
        
        # Ensure config directory exists
        config_path.parent.mkdir(parents=True, exist_ok=True)
        
        # Read existing config or create new
        lines = []
        settings_section_exists = False
        theme_line_exists = False
        
        if config_path.exists():
            lines = config_path.read_text().splitlines()
        
        # Process existing lines
        new_lines = []
        in_settings = False
        
        for line in lines:
            if line.strip() == "[Settings]":
                in_settings = True
                settings_section_exists = True
                new_lines.append(line)
            elif line.strip().startswith("["):
                in_settings = False
                new_lines.append(line)
            elif in_settings and line.strip().startswith("gtk-theme-name="):
                new_lines.append(f"gtk-theme-name={name}")
                theme_line_exists = True
            else:
                new_lines.append(line)
        
        # Add [Settings] section if it doesn't exist
        if not settings_section_exists:
            new_lines.insert(0, "[Settings]")
            new_lines.insert(1, f"gtk-theme-name={name}")
        elif not theme_line_exists:
            # Add theme line to existing [Settings] section
            for i, line in enumerate(new_lines):
                if line.strip() == "[Settings]":
                    new_lines.insert(i + 1, f"gtk-theme-name={name}")
                    break
        
        # Write back
        config_path.write_text("\n".join(new_lines) + "\n")
        log(f"Set GTK theme '{name}' in {config_path}", verbose)
    
    log(f"Applied GTK theme '{name}'", verbose)
    log("Note: GTK applications need to be restarted to see the theme change", verbose)


def apply_theme_with_reload(theme_type: str, name: str, verbose: bool, dry_run: bool, reload_plasma: bool = False) -> None:
    apply_theme(theme_type, name, verbose, dry_run)
    if reload_plasma and not dry_run:
        # Try a non-blocking plasmashell reload to pick up icon/theme changes
        try:
            subprocess.Popen(["plasmashell", "--replace"])
            log("Requested plasmashell reload", verbose)
        except FileNotFoundError:
            log("plasmashell command not found; cannot reload", True)


def list_installed(verbose: bool):
    roots = {
        "plasma-theme": HOME / ".local/share/plasma/desktoptheme",
        "look-and-feel": HOME / ".local/share/plasma/look-and-feel",
        "icons": HOME / ".local/share/icons",
        "colors": HOME / ".local/share/color-schemes",
        "cursors": HOME / ".icons",
        "splash": HOME / ".local/share/plasma/splashscreens",
        "gtk-theme": HOME / ".themes",
    }
    for t, p in roots.items():
        print(f"{t}:")
        if p.exists():
            for child in sorted(p.iterdir()):
                print(f"  {child.name}")
        else:
            print("  (none)")


def remove_installed(theme_type: str, name: str, force: bool, verbose: bool):
    mapping = {
        "plasma-theme": HOME / ".local/share/plasma/desktoptheme" / name,
        "look-and-feel": HOME / ".local/share/plasma/look-and-feel" / name,
        "icons": HOME / ".local/share/icons" / name,
        "colors": HOME / ".local/share/color-schemes" / name,
        "cursors": HOME / ".icons" / name,
        "splash": HOME / ".local/share/plasma/splashscreens" / name,
        "gtk-theme": HOME / ".themes" / name,
    }
    if theme_type not in mapping:
        fatal("Unknown theme type for remove", EXIT_INPUT)
    target = mapping[theme_type]
    if not target.exists():
        fatal("Theme not found", EXIT_INPUT)
    if not force:
        confirm = input(f"Remove {target}? [y/N]: ")
        if confirm.lower() != "y":
            print("Aborted")
            return
    if target.is_dir():
        shutil.rmtree(target)
    else:
        target.unlink()
    log(f"Removed {target}", verbose)


def remove_multiple_themes(themes_list: list, force: bool, verbose: bool):
    """
    Remove multiple themes at once.
    
    Args:
        themes_list: List of tuples containing (theme_type, theme_name)
        force: If True, skip confirmation prompts
        verbose: Enable verbose output
    
    Returns:
        Tuple of (successful_removals, failed_removals)
    """
    mapping = {
        "plasma-theme": HOME / ".local/share/plasma/desktoptheme",
        "look-and-feel": HOME / ".local/share/plasma/look-and-feel",
        "icons": HOME / ".local/share/icons",
        "colors": HOME / ".local/share/color-schemes",
        "cursors": HOME / ".icons",
        "splash": HOME / ".local/share/plasma/splashscreens",
        "gtk-theme": HOME / ".themes",
    }
    
    successful = []
    failed = []
    
    # Validate all themes first
    valid_themes = []
    for theme_type, name in themes_list:
        if theme_type not in mapping:
            failed.append((theme_type, name, "Unknown theme type"))
            continue
        
        target = mapping[theme_type] / name
        if not target.exists():
            failed.append((theme_type, name, "Theme not found"))
            continue
        
        valid_themes.append((theme_type, name, target))
    
    if not valid_themes:
        return successful, failed
    
    # Show what will be removed and confirm
    if not force:
        print("\nThe following themes will be removed:")
        for theme_type, name, target in valid_themes:
            print(f"  • {name} ({theme_type})")
        
        confirm = input(f"\nRemove {len(valid_themes)} theme(s)? [y/N]: ")
        if confirm.lower() != "y":
            print("Aborted")
            for theme_type, name, _ in valid_themes:
                failed.append((theme_type, name, "User cancelled"))
            return successful, failed
    
    # Remove themes
    for theme_type, name, target in valid_themes:
        try:
            if target.is_dir():
                shutil.rmtree(target)
            else:
                target.unlink()
            
            successful.append((theme_type, name))
            log(f"Removed {target}", verbose)
        except Exception as e:
            failed.append((theme_type, name, str(e)))
            log(f"Failed to remove {target}: {e}", verbose)
    
    return successful, failed


def info_installed(theme_type: str, name: str):
    mapping = {
        "plasma-theme": HOME / ".local/share/plasma/desktoptheme" / name,
        "look-and-feel": HOME / ".local/share/plasma/look-and-feel" / name,
        "icons": HOME / ".local/share/icons" / name,
        "colors": HOME / ".local/share/color-schemes" / name,
        "cursors": HOME / ".icons" / name,
        "splash": HOME / ".local/share/plasma/splashscreens" / name,
        "gtk-theme": HOME / ".themes" / name,
    }
    if theme_type not in mapping:
        fatal("Unknown theme type for info", EXIT_INPUT)
        
    target = mapping[theme_type]
    if not target.exists():
        fatal("Theme not found", EXIT_INPUT)
    print(f"Path: {target}")
    # attempt to print metadata files
    for fname in ["metadata.desktop", "metadata.json", "index.theme"]:
        fp = target / fname
        if fp.exists():
            print(f"--- {fname} ---")
            print(fp.read_text(errors="ignore"))


def find_install_script(staging: Path) -> Optional[Path]:
    """Find install script in the staging directory."""
    # Common install script names
    script_names = ["install.sh", "Install.sh", "INSTALL.sh", "setup.sh", "Setup.sh"]
    
    # Check top-level first
    for script_name in script_names:
        script = staging / script_name
        if script.exists() and script.is_file():
            return script
    
    # Check one level deep (for extracted archives with root folder)
    subdirs = [d for d in staging.iterdir() if d.is_dir() and d.name != '__MACOSX']
    if len(subdirs) == 1:
        for script_name in script_names:
            script = subdirs[0] / script_name
            if script.exists() and script.is_file():
                return script
    
    return None


def run_install_script(script_path: Path, verbose: bool, dry_run: bool) -> bool:
    """Run an installation script with user confirmation."""
    if dry_run:
        log(f"[dry-run] Would run install script: {script_path}", verbose)
        return True
    
    print(f"\n{'='*60}")
    print(f"SECURITY WARNING: Install script found!")
    print(f"{'='*60}")
    print(f"Script: {script_path.name}")
    print(f"Location: {script_path}")
    print(f"\nThis script will be executed with your user permissions.")
    print(f"It may install files, modify configurations, or run commands.")
    print(f"\nYou can review the script first:")
    print(f"  cat {script_path}")
    print(f"{'='*60}\n")
    
    response = input("Do you want to run this install script? [y/N]: ")
    if response.lower() != 'y':
        print("Install script skipped.")
        return False
    
    print(f"\nRunning install script in: {script_path.parent}")
    print("(You may need to answer prompts from the script)\n")
    
    try:
        # Make script executable
        script_path.chmod(0o755)
        
        # Run in the script's directory
        result = subprocess.run(
            ["bash", str(script_path)],
            cwd=str(script_path.parent),
            check=False
        )
        
        if result.returncode == 0:
            log(f"Install script completed successfully", verbose)
            return True
        else:
            log(f"Install script exited with code {result.returncode}", True)
            return False
            
    except Exception as e:
        log(f"Error running install script: {e}", True)
        return False


def cmd_install(args) -> None:
    source = args.source
    archive = None
    staging = None
    try:
        archive = resolve_source(source, args.verbose)
        staging = extract_archive(archive, args.verbose)
        
        # Check for install script if GitHub repo and flag is set
        install_script = None
        if args.run_install_script and is_github_url(source):
            install_script = find_install_script(staging)
            if install_script:
                log(f"Found install script: {install_script}", args.verbose)
        
        theme_type, name = detect_theme_type(staging)
        
        # If install script found and user wants to run it
        if install_script and args.run_install_script:
            print("\nGitHub repository detected with install script.")
            script_success = run_install_script(install_script, args.verbose, args.dry_run)
            
            if script_success:
                print("\nInstall script completed.")
                print("Note: The script may have installed the theme already.")
            
            # Cleanup and exit
            if is_url(source) and archive and Path(archive).exists():
                try:
                    Path(archive).unlink()
                except Exception:
                    pass
            
            if staging and staging.exists():
                try:
                    shutil.rmtree(staging)
                except Exception:
                    pass
            
            sys.exit(EXIT_SUCCESS if script_success else EXIT_INSTALL)
        
        # Continue with normal theme detection and installation
        if theme_type is None:
            fatal("Could not detect theme type", EXIT_ARCHIVE)

        if theme_type == "sddm":
            print("Detected SDDM theme (system-level). Manual install required.")
            print(f"Staged at: {staging}")
            # Clean up staging to avoid accumulation
            try:
                if staging and staging.exists():
                    shutil.rmtree(staging)
            except Exception:
                pass
            sys.exit(EXIT_SUCCESS)

        installed_path = install_to_user(staging, theme_type, name or "unnamed", args.force, args.dry_run, args.verbose)
        if args.apply:
            apply_theme_with_reload(theme_type, name or "unnamed", args.verbose, args.dry_run, args.reload_plasma)

        # Cleanup downloaded archive if we created a temp file
        if is_url(source) and archive and Path(archive).exists():
            try:
                Path(archive).unlink()
            except Exception:
                pass

        print(f"Installed: {installed_path}")
        sys.exit(EXIT_SUCCESS)
    except SystemExit:
        raise
    except Exception as e:
        fatal(f"Unexpected error: {e}", EXIT_INSTALL)
    finally:
        # Ensure staging is removed to avoid temporary residue unless dry-run
        try:
            if staging and staging.exists() and not args.dry_run:
                shutil.rmtree(staging)
        except Exception:
            pass


def main():
    parser = argparse.ArgumentParser(prog="theme-installer")
    parser.add_argument("--verbose", action="store_true")
    parser.add_argument("--dry-run", action="store_true")
    parser.add_argument("--force", action="store_true")
    sub = parser.add_subparsers(dest="cmd")

    p_install = sub.add_parser("install")
    p_install.add_argument("source", help="URL or local archive file or KDE Store page")
    p_install.add_argument("--apply", dest="apply", action="store_true", help="Apply after install")
    p_install.add_argument("--reload-plasma", dest="reload_plasma", action="store_true", help="Reload plasmashell after apply (for icons/colors)")
    p_install.add_argument("--run-install-script", dest="run_install_script", action="store_true", 
                          help="Run install script if found (for GitHub repos)")
    p_install.add_argument("--verbose", action="store_true")
    p_install.add_argument("--dry-run", action="store_true")
    p_install.add_argument("--force", action="store_true")

    p_apply = sub.add_parser("apply")
    p_apply.add_argument("theme_type", choices=["plasma-theme","look-and-feel","icons","colors","cursors","splash","gtk-theme"], help="Type")
    p_apply.add_argument("name", help="Theme name")
    p_apply.add_argument("--verbose", action="store_true")
    p_apply.add_argument("--dry-run", action="store_true")
    p_apply.add_argument("--force", action="store_true")
    p_apply.add_argument("--reload-plasma", dest="reload_plasma", action="store_true")

    p_list = sub.add_parser("list")
    p_list.add_argument("--verbose", action="store_true")
    p_list.add_argument("--dry-run", action="store_true")
    p_list.add_argument("--force", action="store_true")

    p_remove = sub.add_parser("remove")
    p_remove.add_argument("theme_type", choices=["plasma-theme","look-and-feel","icons","colors","cursors","splash","gtk-theme"])
    p_remove.add_argument("name")
    p_remove.add_argument("--verbose", action="store_true")
    p_remove.add_argument("--dry-run", action="store_true")
    p_remove.add_argument("--force", action="store_true")

    p_remove_multi = sub.add_parser("remove-multiple", help="Remove multiple themes at once")
    p_remove_multi.add_argument("themes", nargs="+", help="Themes to remove in format 'type:name' (e.g., icons:Nordic colors:Dracula)")
    p_remove_multi.add_argument("--verbose", action="store_true")
    p_remove_multi.add_argument("--dry-run", action="store_true")
    p_remove_multi.add_argument("--force", action="store_true")

    p_info = sub.add_parser("info")
    p_info.add_argument("theme_type", choices=["plasma-theme","look-and-feel","icons","colors","cursors","splash","gtk-theme"])
    p_info.add_argument("name")
    p_info.add_argument("--verbose", action="store_true")
    p_info.add_argument("--dry-run", action="store_true")
    p_info.add_argument("--force", action="store_true")

    args = parser.parse_args()
    # Attach convenience flags used earlier
    args.dry_run = getattr(args, "dry_run", False) or args.__dict__.get("dry_run", False)
    args.force = getattr(args, "force", False)
    args.verbose = getattr(args, "verbose", False)
    args.reload_plasma = getattr(args, "reload_plasma", False)
    args.run_install_script = getattr(args, "run_install_script", False)

    if args.cmd == "install":
        cmd_install(args)
    elif args.cmd == "apply":
        apply_theme_with_reload(args.theme_type, args.name, args.verbose, args.dry_run, args.reload_plasma)
    elif args.cmd == "list":
        list_installed(args.verbose)
    elif args.cmd == "remove":
        remove_installed(args.theme_type, args.name, args.force, args.verbose)
    elif args.cmd == "remove-multiple":
        # Parse theme specifications
        themes_list = []
        valid_types = ["plasma-theme","look-and-feel","icons","colors","cursors","splash","gtk-theme"]
        
        for theme_spec in args.themes:
            if ':' not in theme_spec:
                print(f"Error: Invalid format '{theme_spec}'. Use 'type:name' format (e.g., icons:Nordic)", file=sys.stderr)
                sys.exit(EXIT_INPUT)
            
            theme_type, theme_name = theme_spec.split(':', 1)
            
            if theme_type not in valid_types:
                print(f"Error: Invalid theme type '{theme_type}'. Must be one of: {', '.join(valid_types)}", file=sys.stderr)
                sys.exit(EXIT_INPUT)
            
            themes_list.append((theme_type, theme_name))
        
        successful, failed = remove_multiple_themes(themes_list, args.force, args.verbose)
        
        # Report results
        if successful:
            print(f"\nSuccessfully removed {len(successful)} theme(s):")
            for t_type, t_name in successful:
                print(f"  ✓ {t_name} ({t_type})")
        
        if failed:
            print(f"\nFailed to remove {len(failed)} theme(s):", file=sys.stderr)
            for t_type, t_name, reason in failed:
                print(f"  ✗ {t_name} ({t_type}) - {reason}", file=sys.stderr)
            sys.exit(EXIT_INSTALL)
        
        print(f"\nAll {len(successful)} theme(s) removed successfully!")
    elif args.cmd == "info":
        info_installed(args.theme_type, args.name)
    else:
        parser.print_help()


if __name__ == "__main__":
    main()
