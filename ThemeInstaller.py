#!/usr/bin/env python3
"""
Interactive KDE Theme Installer for Beginners
Easy-to-use menu-based theme installation tool for Fedora KDE
"""

import os
import sys
import subprocess
from pathlib import Path

# Import the main installer functions
try:
    from main import (
        resolve_source, extract_archive, detect_theme_type,
        install_to_user, apply_theme_with_reload, list_installed,
        remove_installed, remove_multiple_themes, info_installed, is_url
    )
except ImportError:
    print("Error: main.py must be in the same directory!")
    sys.exit(1)

HOME = Path.home()

# Popular themes database
POPULAR_THEMES = {
    "1": {
        "name": "WhiteSur (macOS-like)",
        "url": "https://github.com/vinceliuice/WhiteSur-kde",
        "description": "Beautiful macOS Big Sur theme for KDE"
    },
    "2": {
        "name": "Nordic",
        "url": "https://github.com/EliverLara/Nordic",
        "description": "Dark Scandinavian theme"
    },
    "3": {
        "name": "Layan",
        "url": "https://github.com/vinceliuice/Layan-kde",
        "description": "Flat design theme with vibrant colors"
    },
    "4": {
        "name": "Sweet",
        "url": "https://github.com/EliverLara/Sweet",
        "description": "Light and dark candy theme"
    },
    "5": {
        "name": "Orchis",
        "url": "https://github.com/vinceliuice/Orchis-kde",
        "description": "Material Design theme"
    }
}


def clear_screen():
    """Clear the terminal screen"""
    os.system('clear' if os.name != 'nt' else 'cls')


def print_header(title):
    """Print a formatted header"""
    print("\n" + "=" * 60)
    print(f"  {title}")
    print("=" * 60 + "\n")


def print_success(message):
    """Print success message"""
    print(f"\n✓ {message}\n")


def print_error(message):
    """Print error message"""
    print(f"\n✗ Error: {message}\n")


def print_warning(message):
    """Print warning message"""
    print(f"\n⚠ Warning: {message}\n")


def pause():
    """Wait for user to press Enter"""
    input("\nPress Enter to continue...")


def get_choice(prompt, valid_choices):
    """Get user choice with validation"""
    while True:
        choice = input(f"\n{prompt}: ").strip()
        if choice in valid_choices:
            return choice
        print(f"Invalid choice. Please enter one of: {', '.join(valid_choices)}")


def yes_no_prompt(question):
    """Ask a yes/no question"""
    while True:
        answer = input(f"\n{question} (y/n): ").strip().lower()
        if answer in ['y', 'yes']:
            return True
        elif answer in ['n', 'no']:
            return False
        print("Please answer 'y' or 'n'")


def show_main_menu():
    """Display the main menu"""
    clear_screen()
    print_header("KDE Theme Installer - Main Menu")
    print("1. Install Popular Theme")
    print("2. Install Theme from URL")
    print("3. Install Theme from Local File")
    print("4. View Installed Themes")
    print("5. Remove Installed Theme")
    print("6. Remove Multiple Themes")
    print("7. View Theme Information")
    print("8. Help & Tips")
    print("9. Exit")


def show_popular_themes():
    """Show list of popular themes"""
    clear_screen()
    print_header("Popular KDE Themes")
    
    for key, theme in POPULAR_THEMES.items():
        print(f"{key}. {theme['name']}")
        print(f"   {theme['description']}")
        print()
    
    print("0. Back to Main Menu")


def install_popular_theme():
    """Install a theme from the popular themes list"""
    show_popular_themes()
    
    valid_choices = list(POPULAR_THEMES.keys()) + ['0']
    choice = get_choice("Select a theme number (0 to go back)", valid_choices)
    
    if choice == '0':
        return
    
    theme = POPULAR_THEMES[choice]
    clear_screen()
    print_header(f"Installing: {theme['name']}")
    print(f"Description: {theme['description']}")
    print(f"Source: {theme['url']}")
    
    if not yes_no_prompt("Do you want to install this theme?"):
        print("Installation cancelled.")
        pause()
        return
    
    install_from_url(theme['url'], theme['name'])


def install_from_url(url, theme_name=None):
    """Install theme from URL"""
    print("\n⏳ Downloading and installing theme...")
    print("This may take a few minutes depending on your internet speed.\n")
    
    try:
        # Download
        print("📥 Downloading...")
        archive = resolve_source(url, verbose=True)
        
        # Extract
        print("\n📦 Extracting archive...")
        staging = extract_archive(archive, verbose=True)
        
        # Detect type
        print("\n🔍 Detecting theme type...")
        theme_type, detected_name = detect_theme_type(staging)
        
        if theme_type is None:
            print_error("Could not detect theme type. The archive may not contain a valid theme.")
            pause()
            return
        
        name = detected_name or theme_name or "UnknownTheme"
        
        print(f"\nDetected theme type: {theme_type}")
        print(f"Theme name: {name}")
        
        # Check if exists
        mapping = {
            "plasma-theme": HOME / ".local/share/plasma/desktoptheme" / name,
            "look-and-feel": HOME / ".local/share/plasma/look-and-feel" / name,
            "icons": HOME / ".local/share/icons" / name,
            "colors": HOME / ".local/share/color-schemes" / name,
            "cursors": HOME / ".icons" / name,
            "splash": HOME / ".local/share/plasma/splashscreens" / name,
            "gtk-theme": HOME / ".themes" / name,
        }
        
        target = mapping.get(theme_type)
        force = False
        
        if target and target.exists():
            print_warning(f"Theme '{name}' is already installed at: {target}")
            if yes_no_prompt("Do you want to overwrite it?"):
                force = True
            else:
                print("Installation cancelled.")
                # Cleanup
                import shutil
                try:
                    if staging.exists():
                        shutil.rmtree(staging)
                    if is_url(url) and archive.exists():
                        archive.unlink()
                except Exception:
                    pass
                pause()
                return
        
        # Install
        print("\n📥 Installing theme...")
        installed_path = install_to_user(staging, theme_type, name, force, False, True)
        
        print_success(f"Theme installed successfully!")
        print(f"Location: {installed_path}")
        
        # Ask to apply
        if yes_no_prompt("Do you want to apply this theme now?"):
            print("\n🎨 Applying theme...")
            reload = yes_no_prompt("Reload Plasma after applying? (Recommended for icon/color themes)")
            apply_theme_with_reload(theme_type, name, True, False, reload)
            print_success("Theme applied!")
            print("\nNote: Some changes may require logging out and back in.")
        
        # Cleanup
        import shutil
        try:
            if staging.exists():
                shutil.rmtree(staging)
            if is_url(url) and archive.exists():
                archive.unlink()
        except Exception:
            pass
        
    except KeyboardInterrupt:
        print("\n\n✗ Installation cancelled by user.")
    except Exception as e:
        print_error(f"Installation failed: {e}")
    
    pause()


def install_from_url_menu():
    """Menu for installing from URL"""
    clear_screen()
    print_header("Install Theme from URL")
    print("You can install themes from:")
    print("  • GitHub repositories (e.g., https://github.com/user/theme)")
    print("  • KDE Store pages (e.g., https://store.kde.org/p/1234567)")
    print("  • Direct download links to .zip or .tar.gz files")
    print()
    
    url = input("Enter theme URL (or 'back' to cancel): ").strip()
    
    if url.lower() == 'back' or not url:
        return
    
    if not is_url(url):
        print_error("Invalid URL. URLs must start with http:// or https://")
        pause()
        return
    
    install_from_url(url)


def install_from_file_menu():
    """Menu for installing from local file"""
    clear_screen()
    print_header("Install Theme from Local File")
    print("Enter the full path to your theme archive file")
    print("(Must be a .zip, .tar.gz, .tar.xz, or .tar file)")
    print()
    
    filepath = input("Enter file path (or 'back' to cancel): ").strip()
    
    if filepath.lower() == 'back' or not filepath:
        return
    
    # Expand ~ and resolve path
    filepath = os.path.expanduser(filepath)
    path = Path(filepath)
    
    if not path.exists():
        print_error(f"File not found: {filepath}")
        pause()
        return
    
    if not path.is_file():
        print_error(f"Not a file: {filepath}")
        pause()
        return
    
    install_from_url(str(path))


def view_installed_themes():
    """Display all installed themes"""
    clear_screen()
    print_header("Installed Themes")
    
    print("Here are all the themes installed on your system:\n")
    
    try:
        list_installed(False)
    except Exception as e:
        print_error(f"Failed to list themes: {e}")
    
    pause()


def remove_theme_menu():
    """Menu for removing a theme"""
    clear_screen()
    print_header("Remove Installed Theme")
    
    print("First, let's see what themes you have installed:\n")
    list_installed(False)
    
    print("\nTheme Types:")
    print("  1. plasma-theme")
    print("  2. look-and-feel")
    print("  3. icons")
    print("  4. colors")
    print("  5. cursors")
    print("  6. splash")
    print("  7. gtk-theme")
    print("  0. Cancel")
    
    type_map = {
        "1": "plasma-theme",
        "2": "look-and-feel",
        "3": "icons",
        "4": "colors",
        "5": "cursors",
        "6": "splash",
        "7": "gtk-theme"
    }
    
    choice = get_choice("\nSelect theme type to remove", list(type_map.keys()) + ['0'])
    
    if choice == '0':
        return
    
    theme_type = type_map[choice]
    theme_name = input(f"\nEnter the exact name of the {theme_type} to remove: ").strip()
    
    if not theme_name:
        print("No theme name provided. Cancelled.")
        pause()
        return
    
    print_warning(f"You are about to remove: {theme_name} ({theme_type})")
    
    if yes_no_prompt("Are you sure you want to remove this theme?"):
        try:
            remove_installed(theme_type, theme_name, True, True)
            print_success(f"Theme '{theme_name}' removed successfully!")
        except Exception as e:
            print_error(f"Failed to remove theme: {e}")
    else:
        print("Removal cancelled.")
    
    pause()


def remove_multiple_themes_menu():
    """Menu for removing multiple themes at once"""
    clear_screen()
    print_header("Remove Multiple Themes")
    
    print("First, let's see what themes you have installed:\n")
    list_installed(False)
    
    print("\n📌 Instructions:")
    print("  • You can select multiple themes to remove")
    print("  • Enter each theme with its type and name")
    print("  • Type 'done' when you're finished adding themes")
    print("  • Type 'cancel' to abort\n")
    
    type_map = {
        "1": "plasma-theme",
        "2": "look-and-feel",
        "3": "icons",
        "4": "colors",
        "5": "cursors",
        "6": "splash",
        "7": "gtk-theme"
    }
    
    themes_to_remove = []
    
    while True:
        print("\n" + "-" * 60)
        print(f"Currently selected: {len(themes_to_remove)} theme(s)")
        if themes_to_remove:
            print("\nSelected themes:")
            for i, (t_type, t_name) in enumerate(themes_to_remove, 1):
                print(f"  {i}. {t_name} ({t_type})")
        
        print("\nTheme Types:")
        print("  1. plasma-theme")
        print("  2. look-and-feel")
        print("  3. icons")
        print("  4. colors")
        print("  5. cursors")
        print("  6. splash")
        print("  7. gtk-theme")
        
        choice = input("\nSelect theme type (1-7), 'done' to finish, or 'cancel': ").strip().lower()
        
        if choice == 'done':
            break
        elif choice == 'cancel':
            print("Cancelled.")
            pause()
            return
        elif choice not in type_map:
            print_error("Invalid choice. Please select 1-7, 'done', or 'cancel'")
            continue
        
        theme_type = type_map[choice]
        theme_name = input(f"Enter the exact name of the {theme_type}: ").strip()
        
        if not theme_name:
            print("No theme name provided. Skipping.")
            continue
        
        # Check for duplicates
        if (theme_type, theme_name) in themes_to_remove:
            print_warning(f"Theme '{theme_name}' ({theme_type}) is already in the list!")
            continue
        
        themes_to_remove.append((theme_type, theme_name))
        print_success(f"Added: {theme_name} ({theme_type})")
    
    if not themes_to_remove:
        print("\nNo themes selected for removal.")
        pause()
        return
    
    # Confirm and remove
    clear_screen()
    print_header("Confirm Removal")
    print(f"\n⚠️  You are about to remove {len(themes_to_remove)} theme(s):\n")
    for i, (t_type, t_name) in enumerate(themes_to_remove, 1):
        print(f"  {i}. {t_name} ({t_type})")
    
    if not yes_no_prompt("\nAre you sure you want to remove all these themes?"):
        print("Removal cancelled.")
        pause()
        return
    
    print("\n⏳ Removing themes...")
    
    try:
        successful, failed = remove_multiple_themes(themes_to_remove, True, True)
        
        # Show results
        clear_screen()
        print_header("Removal Results")
        
        if successful:
            print(f"\n✅ Successfully removed {len(successful)} theme(s):")
            for t_type, t_name in successful:
                print(f"  ✓ {t_name} ({t_type})")
        
        if failed:
            print(f"\n❌ Failed to remove {len(failed)} theme(s):")
            for t_type, t_name, reason in failed:
                print(f"  ✗ {t_name} ({t_type}) - {reason}")
        
        if successful and not failed:
            print_success("All themes removed successfully!")
        
    except Exception as e:
        print_error(f"Failed to remove themes: {e}")
    
    pause()


def view_theme_info_menu():
    """Menu for viewing theme information"""
    clear_screen()
    print_header("View Theme Information")
    
    print("Theme Types:")
    print("  1. plasma-theme")
    print("  2. look-and-feel")
    print("  3. icons")
    print("  4. colors")
    print("  5. cursors")
    print("  6. splash")
    print("  7. gtk-theme")
    print("  0. Cancel")
    
    type_map = {
        "1": "plasma-theme",
        "2": "look-and-feel",
        "3": "icons",
        "4": "colors",
        "5": "cursors",
        "6": "splash",
        "7": "gtk-theme"
    }
    
    choice = get_choice("\nSelect theme type", list(type_map.keys()) + ['0'])
    
    if choice == '0':
        return
    
    theme_type = type_map[choice]
    theme_name = input(f"\nEnter the exact name of the {theme_type}: ").strip()
    
    if not theme_name:
        print("No theme name provided. Cancelled.")
        pause()
        return
    
    clear_screen()
    print_header(f"Theme Information: {theme_name}")
    
    try:
        info_installed(theme_type, theme_name)
    except Exception as e:
        print_error(f"Failed to get theme info: {e}")
    
    pause()


def show_help():
    """Display help information"""
    clear_screen()
    print_header("Help & Tips")
    
    print("📚 How to Use This Tool:")
    print("-" * 60)
    print()
    print("1. INSTALLING THEMES:")
    print("   • Choose 'Install Popular Theme' for curated themes")
    print("   • Use 'Install from URL' for themes from websites")
    print("   • Use 'Install from Local File' if you downloaded a theme")
    print()
    print("2. FINDING MORE THEMES:")
    print("   • KDE Store: https://store.kde.org/browse?cat=104")
    print("   • GitHub: Search for 'KDE theme' or 'Plasma theme'")
    print()
    print("3. THEME TYPES EXPLAINED:")
    print("   • look-and-feel: Complete desktop appearance (recommended)")
    print("   • plasma-theme: Panel and desktop widget styling")
    print("   • icons: Icon set for files and applications")
    print("   • colors: Color scheme for windows and apps")
    print("   • gtk-theme: Styling for GTK apps (Firefox, etc.)")
    print("   • cursors: Mouse cursor design")
    print()
    print("4. TIPS:")
    print("   • Always apply themes after installation")
    print("   • Log out and back in if changes don't appear")
    print("   • Keep backups of themes you like")
    print("   • Some themes require dependencies to be installed")
    print()
    print("5. TROUBLESHOOTING:")
    print("   • If a theme doesn't apply, check it's the right type")
    print("   • GTK themes need apps to restart to take effect")
    print("   • Look-and-feel themes may need plasma restart")
    print()
    print("6. WHERE ARE THEMES INSTALLED?")
    print(f"   • look-and-feel: {HOME}/.local/share/plasma/look-and-feel/")
    print(f"   • icons: {HOME}/.local/share/icons/")
    print(f"   • gtk-theme: {HOME}/.themes/")
    print()
    
    pause()


def main():
    """Main program loop"""
    while True:
        try:
            show_main_menu()
            choice = get_choice("Select an option (1-9)", 
                              ['1', '2', '3', '4', '5', '6', '7', '8', '9'])
            
            if choice == '1':
                install_popular_theme()
            elif choice == '2':
                install_from_url_menu()
            elif choice == '3':
                install_from_file_menu()
            elif choice == '4':
                view_installed_themes()
            elif choice == '5':
                remove_theme_menu()
            elif choice == '6':
                remove_multiple_themes_menu()
            elif choice == '7':
                view_theme_info_menu()
            elif choice == '8':
                show_help()
            elif choice == '9':
                clear_screen()
                print_header("Thank You!")
                print("Thanks for using KDE Theme Installer!")
                print("Enjoy your beautiful new themes! 🎨\n")
                sys.exit(0)
                
        except KeyboardInterrupt:
            print("\n\n✗ Interrupted by user.")
            if yes_no_prompt("Do you want to exit?"):
                clear_screen()
                print("\nGoodbye! 👋\n")
                sys.exit(0)
        except Exception as e:
            print_error(f"An unexpected error occurred: {e}")
            pause()


if __name__ == "__main__":
    # Check if running on KDE
    desktop = os.environ.get('XDG_CURRENT_DESKTOP', '')
    if 'KDE' not in desktop.upper():
        print_warning("This tool is designed for KDE Plasma desktop.")
        if not yes_no_prompt("Continue anyway?"):
            sys.exit(0)
    
    try:
        main()
    except Exception as e:
        print_error(f"Fatal error: {e}")
        sys.exit(1)
