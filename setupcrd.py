#!/usr/bin/env python3
"""
Automate Chrome Remote Desktop host installation (no --pin argument).
Reordered: install XFCE desktop first, then other prerequisites and CRD package.

Limitations:
 - You must complete Google's headless auth step manually: the script prints
   a URL to open in a browser where you sign in and get an authorization code.
 - This script is intended for Debian/Ubuntu based systems.
 - The script does NOT set or pass any PIN to the registration command.
   You may be asked to set one through the web UI after registration.
Usage:
  python3 setup_crd_no_pin.py
"""
import os
import shutil
import subprocess
import sys
from pathlib import Path

CRD_DEB_URL = "https://dl.google.com/linux/direct/chrome-remote-desktop_current_amd64.deb"

def run(cmd, check=True, **kwargs):
    print(f"> {' '.join(cmd)}")
    return subprocess.run(cmd, check=check, **kwargs)

def ensure_root_available():
    if shutil.which("sudo") is None:
        print("sudo is required but not found. Install sudo and re-run.")
        sys.exit(1)

def ensure_debian_like():
    if not Path("/etc/debian_version").exists():
        print("This script expects a Debian/Ubuntu-based system (has /etc/debian_version).")
        print("You may be able to adapt it for other distros manually.")
        sys.exit(1)

def apt_update_install(packages):
    run(["sudo", "apt", "update"])
    run(["sudo", "apt", "install", "-y"] + packages)

def install_desktop_and_xorg():
    # Minimal XFCE desktop + xorg and lightweight greeter
    packages = [
        "xfce4", "xfce4-terminal", "xorg", "dbus-x11", "lightdm"
    ]
    print("Installing minimal desktop environment (xfce4 + xorg). This may take a while.")
    apt_update_install(packages)

def download_and_install_crd(tmp_deb="/tmp/crd.deb"):
    print("Downloading Chrome Remote Desktop package...")
    run(["wget", "-O", tmp_deb, CRD_DEB_URL])
    print("Installing package (may prompt for sudo)...")
    run(["sudo", "apt", "install", "-y", tmp_deb])
    try:
        os.remove(tmp_deb)
    except OSError:
        pass

def ensure_prereqs():
    print("Installing prerequisites (wget, dbus-x11, xdg-utils, curl)...")
    apt_update_install(["wget", "dbus", "dbus-x11", "xdg-utils", "curl"])

def create_session_file(username):
    home = Path("/home") / username
    session_file = home / ".chrome-remote-desktop-session"
    session_contents = "exec /usr/bin/xfce4-session\n"
    if session_file.exists():
        print(f"{session_file} already exists; leaving it as-is.")
        return
    print(f"Writing session file to {session_file}")
    # ensure home exists (in some container contexts it might not be standard)
    run(["sudo", "mkdir", "-p", str(home)])
    run(["sudo", "chown", f"{username}:{username}", str(home)])
    with open("/tmp/chrome-remote-desktop-session.tmp", "w") as f:
        f.write(session_contents)
    run(["sudo", "mv", "/tmp/chrome-remote-desktop-session.tmp", str(session_file)])
    run(["sudo", "chown", f"{username}:{username}", str(session_file)])
    run(["sudo", "chmod", "644", str(session_file)])

def add_user_to_group(username):
    print(f"Adding {username} to chrome-remote-desktop group (if present).")
    run(["sudo", "groupadd", "-f", "chrome-remote-desktop"])
    run(["sudo", "usermod", "-aG", "chrome-remote-desktop", username])

def finish_setup_with_auth_code(auth_code, username):
    # Path to start-host binary (try common locations)
    start_host_candidates = [
        "/opt/google/chrome-remote-desktop/chrome-remote-desktop-host",
        "/opt/google/chrome-remote-desktop/start-host"
    ]
    start_host = None
    for cand in start_host_candidates:
        if os.path.exists(cand):
            start_host = cand
            break

    if not start_host:
        print("Could not find chrome-remote-desktop start-host binary. Aborting.")
        sys.exit(1)

    redirect_url = "https://remotedesktop.google.com/_/oauthredirect"
    cmd = [
        "sudo", start_host,
        "--code=" + auth_code,
        "--redirect-url=" + redirect_url,
        "--name=" + ("host-" + os.uname().nodename)
        # NOTE: intentionally NOT passing --pin
    ]
    print("\nRegistering this machine with Chrome Remote Desktop (this requires sudo).")
    print("If the command succeeds, your machine will appear under your Google account's Remote Access devices.")
    run(cmd)

def main():
    ensure_root_available()
    ensure_debian_like()

    username = os.getenv("SUDO_USER") or os.getenv("USER") or "ubuntu"
    print(f"Using user: {username}")

    print("\nSTEP 1 — Install desktop environment (XFCE + Xorg) first")
    install_desktop_and_xorg()

    print("\nSTEP 2 — Install prerequisites (wget, dbus-x11, xdg-utils, curl)")
    ensure_prereqs()

    print("\nSTEP 3 — Install Chrome Remote Desktop package")
    download_and_install_crd()

    print("\nSTEP 4 — Create session file so Chrome Remote Desktop knows which DE to start")
    create_session_file(username)

    add_user_to_group(username)

    print("\nFINAL STEP — Authorization: You must give the script an authorization code.")
    print("Open this URL in a browser (while signed into the Google account you want to use):")
    print("  https://remotedesktop.google.com/headless")
    print("Follow the instructions there and it will display a long authorization code (starts with '4/' usually).")
    auth_code = input("\nPaste the authorization code here (the long string you got from Google) and press Enter: ").strip()
    if not auth_code:
        print("No code entered. Exiting.")
        sys.exit(1)

    finish_setup_with_auth_code(auth_code, username)

    print("\nDone. Wait a minute, then check https://remotedesktop.google.com/access to see your machine.")
    print("Note: Because this script did not pass a --pin, you may be prompted to set a PIN through the Google Remote Desktop web UI.")

if __name__ == "__main__":
    main()
