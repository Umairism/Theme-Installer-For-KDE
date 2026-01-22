# KDE Theme Installer

> A powerful yet user-friendly theme installation tool for KDE Plasma desktop on Fedora Linux

![KDE Plasma](https://img.shields.io/badge/KDE-Plasma-1d99f3?style=for-the-badge&logo=kde)
![Python](https://img.shields.io/badge/Python-3.8+-3776ab?style=for-the-badge&logo=python&logoColor=white)
![License](https://img.shields.io/badge/License-MIT-green?style=for-the-badge)

## What is This?

KDE Theme Installer is a beginner-friendly tool that makes installing and managing KDE themes as easy as a few clicks. No more struggling with terminal commands or confusing manual installations — this tool handles everything for you!

Whether you're new to Linux or a seasoned user, this installer helps you:
- Install themes from popular sources with one click
- Download themes directly from URLs or GitHub repos
- Install themes from local archive files
- View all your installed themes at a glance
- Remove single or multiple themes easily
- Apply themes instantly with optional Plasma reloading

## Features

### Supported Theme Types

- **Look-and-Feel** - Complete desktop appearance packages
- **Plasma Themes** - Panel and widget styling
- **Icon Themes** - Custom icon sets for files and apps
- **Color Schemes** - Window and application colors
- **GTK Themes** - Styling for GTK-based apps (Firefox, GIMP, etc.)
- **Cursors** - Custom mouse cursor designs
- **Splash Screens** - Boot and login splash screens

### 🛠️ Two Ways to Use

#### 1. **Interactive Menu** (Recommended for Beginners)
Beautiful, easy-to-navigate menu interface with step-by-step guidance.

```bash
python3 ThemeInstaller.py
```

#### 2. **Command-Line Interface** (For Advanced Users)
Powerful CLI for automation and scripting.

```bash
python3 main.py [command] [options]
```

### Key Capabilities

- ✅ **Multi-Source Installation**: KDE Store, GitHub repos, direct URLs, or local files
- ✅ **Smart Theme Detection**: Automatically detects theme types
- ✅ **Safe Installation**: User-level installations only (no system modifications)
- ✅ **Bulk Operations**: Remove multiple themes in one go
- ✅ **Security Features**: No path traversal, no symlinks, SSL enforced
- ✅ **GitHub Integration**: Can run install scripts from GitHub repos
- ✅ **Popular Themes Database**: Curated list of beautiful themes

## Getting Started

### Prerequisites

- **Operating System**: Fedora KDE (optimized for KDE Plasma desktop)
- **Python**: Version 3.8 or higher
- **Dependencies**: `requests` library

### Installation

1. **Clone or download this repository**:
   ```bash
   cd ~/Downloads
   git clone https://github.com/umairism/Theme-Installer-For-KDE.git
   cd Theme-Installer-For-KDE
   ```

2. **Install required Python packages**:
   ```bash
   pip3 install requests
   ```

3. **Make the scripts executable** (optional):
   ```bash
   chmod +x main.py ThemeInstaller.py
   ```

4. **You're ready!**

## Usage Guide

### Interactive Menu Mode

Perfect for beginners! Just run:

```bash
python3 ThemeInstaller.py
```

You'll see a friendly menu with these options:

```
════════════════════════════════════════════════════════════
  KDE Theme Installer - Main Menu
════════════════════════════════════════════════════════════

1. Install Popular Theme
2. Install Theme from URL
3. Install Theme from Local File
4. View Installed Themes
5. Remove Installed Theme
6. Remove Multiple Themes
7. View Theme Information
8. Help & Tips
9. Exit
```

#### Install a Popular Theme

Select option **1** to browse and install from our curated list of popular themes like:
- WhiteSur (macOS-like)
- Nordic (Dark Scandinavian)
- Layan (Flat design)
- Sweet (Candy theme)
- Orchis (Material Design)

#### Install from URL

Select option **2** and paste any of these:
- KDE Store pages: `https://store.kde.org/p/1234567`
- GitHub repos: `https://github.com/user/theme-repo`
- Direct download links: `https://example.com/theme.tar.gz`

#### Install from Local File

Select option **3** if you've already downloaded a theme archive (`.zip`, `.tar.gz`, `.tar.xz`).

#### Remove Multiple Themes

Select option **6** for bulk removal:
1. View your installed themes
2. Select themes one by one
3. Type `done` when finished
4. Confirm and remove all at once

### Command-Line Interface

For power users and automation:

#### Install a Theme

```bash
# From URL
python3 main.py install https://github.com/user/theme-repo

# From local file
python3 main.py install ~/Downloads/mytheme.tar.gz

# Install and apply immediately
python3 main.py install https://store.kde.org/p/1234567 --apply

# With Plasma reload
python3 main.py install ~/theme.tar.gz --apply --reload-plasma
```

#### List Installed Themes

```bash
python3 main.py list
```

#### Remove a Single Theme

```bash
python3 main.py remove icons Nordic
python3 main.py remove colors Dracula --force
```

#### Remove Multiple Themes

```bash
# Remove multiple themes at once
python3 main.py remove-multiple icons:Nordic colors:Dracula gtk-theme:Arc-Dark

# Force removal without confirmation
python3 main.py remove-multiple --force icons:Nordic colors:Breeze

# Verbose output
python3 main.py remove-multiple --verbose icons:Nordic gtk-theme:Arc-Dark
```

#### Apply a Theme

```bash
python3 main.py apply look-and-feel org.kde.breezedark.desktop
python3 main.py apply icons Nordic --reload-plasma
```

#### View Theme Information

```bash
python3 main.py info icons Nordic
```

## Examples

### Example 1: Install WhiteSur Theme from GitHub

**Interactive Mode:**
1. Run `python3 ThemeInstaller.py`
2. Select option **1** (Popular Themes)
3. Choose **1** for WhiteSur
4. Confirm installation
5. Choose to apply the theme

**Command-Line:**
```bash
python3 main.py install https://github.com/vinceliuice/WhiteSur-kde --apply
```

### Example 2: Clean Up Old Themes

```bash
# Remove multiple old themes in one command
python3 main.py remove-multiple \
    icons:OldIconTheme \
    colors:OldColorScheme \
    gtk-theme:OldGtkTheme \
    plasma-theme:OldPlasmaTheme
```

### Example 3: Install from KDE Store

```bash
python3 main.py install https://store.kde.org/p/1301790 --apply --reload-plasma
```

## Security Features

Your safety is our priority! This tool includes:

- ✅ **No System Modifications**: Installs only to user directories
- ✅ **Path Traversal Protection**: Prevents malicious archive extraction
- ✅ **Symlink Safety**: Ignores symbolic links during extraction
- ✅ **SSL Enforcement**: All downloads use HTTPS
- ✅ **Size Limits**: Prevents resource exhaustion attacks
- ✅ **Confirmation Prompts**: Prevents accidental deletions

## Where Are Themes Installed?

All themes are installed to user-level directories:

| Theme Type | Installation Path |
|------------|------------------|
| Look-and-Feel | `~/.local/share/plasma/look-and-feel/` |
| Plasma Themes | `~/.local/share/plasma/desktoptheme/` |
| Icons | `~/.local/share/icons/` |
| Color Schemes | `~/.local/share/color-schemes/` |
| Cursors | `~/.icons/` |
| Splash Screens | `~/.local/share/plasma/splashscreens/` |
| GTK Themes | `~/.themes/` |

## Troubleshooting

### Theme Doesn't Apply

**Problem**: Installed a theme but it's not showing up or applying.

**Solutions**:
- Log out and log back in
- For icon themes, use `--reload-plasma` flag
- Make sure you selected the correct theme type
- Some themes require dependencies (check theme documentation)

### GTK Apps Not Themed

**Problem**: GTK applications (Firefox, GIMP) don't match the theme.

**Solutions**:
- Restart the GTK applications
- Install the theme as `gtk-theme` type
- Check if the theme includes GTK support

### Download Fails

**Problem**: Can't download from GitHub or KDE Store.

**Solutions**:
- Check your internet connection
- Verify the URL is correct
- Some repos may require `--run-install-script` flag
- Try downloading manually and using local file option

### Permission Denied

**Problem**: Getting permission errors during installation.

**Solutions**:
- Don't use `sudo` (not needed for user-level themes)
- Check your home directory permissions
- Make sure the theme directories exist

## Advanced Usage

### Running Install Scripts from GitHub

Some GitHub repositories include their own install scripts:

```bash
python3 main.py install https://github.com/user/theme --run-install-script
```

### Dry Run Mode

Test what would happen without making changes:

```bash
python3 main.py install ~/theme.tar.gz --dry-run
python3 main.py remove-multiple --dry-run icons:Test colors:Test
```

### Force Operations

Skip confirmation prompts (use with caution):

```bash
python3 main.py install ~/theme.tar.gz --force
python3 main.py remove icons Nordic --force
```

### Verbose Output

Get detailed information about what's happening:

```bash
python3 main.py install ~/theme.tar.gz --verbose
python3 main.py remove-multiple --verbose icons:Nordic colors:Dracula
```

## Contributing

We love contributions! Here's how you can help:

1. **Report Bugs**: Open an issue with details
2. **Suggest Features**: Share your ideas
3. **Improve Documentation**: Fix typos, add examples
4. **Submit Code**: Fork, code, and create a pull request

## Acknowledgments

- KDE Community for the amazing desktop environment
- Theme creators who make KDE beautiful
- All contributors and users of this tool

## Support & Community

- **Issues**: [GitHub Issues](https://github.com/umairism/Theme-Installer-For-KDE/issues)
- **Discussions**: [GitHub Discussions](https://github.com/umairism/Theme-Installer-For-KDE/discussions)
- **KDE Store**: [store.kde.org](https://store.kde.org)

## Roadmap

Future features we're considering:

- [ ] Theme backup and restore
- [ ] Theme preview before installation
- [ ] Automatic theme updates
- [ ] Theme collections/bundles
- [ ] GUI application (Qt-based)
- [ ] Support for other distros
- [ ] Theme ratings and reviews

## Exit Codes

When using the command-line interface:

| Code | Meaning |
|------|---------|
| 0 | Success |
| 1 | Input error (invalid arguments) |
| 2 | Network error (download failed) |
| 3 | Archive error (extraction failed) |
| 4 | Installation error (install/remove failed) |

---

<div align="center">


If this tool helped you beautify your desktop, consider giving it a ⭐!

[Report Bug](https://github.com/yourusername/Theme-Installer-For-KDE/issues) · [Request Feature](https://github.com/yourusername/Theme-Installer-For-KDE/issues) · [Documentation](https://github.com/yourusername/Theme-Installer-For-KDE/wiki)

</div>
