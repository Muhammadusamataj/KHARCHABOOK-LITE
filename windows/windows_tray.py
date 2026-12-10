"""Windows-only user-session tray for the existing desktop server."""
import subprocess

RUN_KEY = r'Software\Microsoft\Windows\CurrentVersion\Run'
RUN_VALUE = 'KharchaBookLite'


def is_installed_executable(executable, local_app_data):
    """Accept the default installation and custom paths registered by Setup."""
    from pathlib import Path
    import winreg

    exe = Path(executable).resolve()
    if exe.name.casefold() != 'kharchabook.exe':
        return False
    if local_app_data and exe.parent == (Path(local_app_data)/'Programs'/'KharchaBook Lite').resolve():
        return True
    try:
        with winreg.OpenKey(winreg.HKEY_CURRENT_USER,
                            r'Software\Microsoft\Windows\CurrentVersion\Uninstall\KharchaBookLite') as key:
            location, value_type = winreg.QueryValueEx(key, 'InstallLocation')
        return value_type == winreg.REG_SZ and bool(location) and exe.parent == Path(location).resolve()
    except (OSError, ValueError):
        return False


def startup_command(executable):
    return subprocess.list2cmdline([str(executable), '--tray'])


def starts_with_windows(executable):
    import winreg

    try:
        with winreg.OpenKey(winreg.HKEY_CURRENT_USER, RUN_KEY) as key:
            return winreg.QueryValueEx(key, RUN_VALUE)[0] == startup_command(executable)
    except FileNotFoundError:
        return False


def set_startup(executable, enabled):
    import winreg

    if enabled:
        with winreg.CreateKey(winreg.HKEY_CURRENT_USER, RUN_KEY) as key:
            winreg.SetValueEx(key, RUN_VALUE, 0, winreg.REG_SZ, startup_command(executable))
    else:
        try:
            with winreg.OpenKey(winreg.HKEY_CURRENT_USER, RUN_KEY, 0, winreg.KEY_SET_VALUE | winreg.KEY_QUERY_VALUE) as key:
                if winreg.QueryValueEx(key, RUN_VALUE)[0] == startup_command(executable):
                    winreg.DeleteValue(key, RUN_VALUE)
        except FileNotFoundError:
            pass


def wait_for_user(icon_path, status):
    """Return True to reopen the existing desktop server, False for clean exit."""
    from PIL import Image
    from pystray import Icon, Menu, MenuItem

    reopen = False

    def choose_open(icon, item):
        nonlocal reopen
        reopen = True
        icon.stop()

    def choose_exit(icon, item):
        icon.stop()

    with Image.open(icon_path) as original:
        artwork = original.convert('RGBA')
    with artwork:
        menu = Menu(
            MenuItem(lambda _: status(), None, enabled=False),
            MenuItem('Open Diwan-e-Hisaab', choose_open, default=True),
            MenuItem('Exit Diwan-e-Hisaab Completely', choose_exit),
        )
        Icon('KharchaBookLite', artwork, 'Diwan-e-Hisaab', menu).run()
    return reopen
