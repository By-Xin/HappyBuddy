from __future__ import annotations

import argparse


def main(argv: list[str] | None = None) -> None:
    parser = argparse.ArgumentParser(prog="buddy-companion")
    parser.add_argument("--settings", action="store_true", help="open the settings window and exit")
    args = parser.parse_args(argv)

    if args.settings:
        from .settings_window import SettingsWindow

        SettingsWindow().show()
        return

    from .tray_app import BuddyCompanionApp

    BuddyCompanionApp().run()


if __name__ == "__main__":
    main()
