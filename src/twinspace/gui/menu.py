"""Localized macOS menu bar built on Toga's standard command groups.

Toga's Cocoa backend ships hard-coded English labels for its standard commands
and creates separate groups for them. This module rebinds every command to a
localized group with Toga's HIG order values, so the menu bar has no duplicate
menus and switches language in real time along with the rest of the UI.
"""

from __future__ import annotations

from typing import Any

from toga import Command, Group, Key

from twinspace.core.i18n import t

# Preserve Toga's standard group order so macOS menus keep their HIG positions.
_GROUP_ORDER: dict[str, int] = {
    "app": -100,
    "file": -30,
    "edit": -20,
    "view": -10,
    "window": 90,
    "help": 100,
}
_GROUP_LABEL_KEYS: dict[str, str] = {
    "file": "menu_group_file",
    "edit": "menu_group_edit",
    "view": "menu_group_view",
    "window": "menu_group_window",
    "help": "menu_group_help",
}

# Standard commands with explicit ids (created by toga.App).
_STANDARD_BY_ID: dict[str, tuple[str, str]] = {
    "about": ("menu_about", "app"),
    "preferences": ("menu_preferences", "app"),
    "request_exit": ("menu_quit", "app"),
    "visit_homepage": ("menu_visit_homepage", "help"),
}
# Cocoa-created standard commands have generated ids; match their English text.
_STANDARD_BY_TEXT: dict[str, tuple[str, str]] = {
    "Hide Others": ("menu_hide_others", "app"),
    "Show All": ("menu_show_all", "app"),
    "Close": ("menu_close", "file"),
    "Close All": ("menu_close_all", "file"),
    "Undo": ("menu_undo", "edit"),
    "Redo": ("menu_redo", "edit"),
    "Cut": ("menu_cut", "edit"),
    "Copy": ("menu_copy", "edit"),
    "Paste": ("menu_paste", "edit"),
    "Paste and Match Style": ("menu_paste_and_match_style", "edit"),
    "Delete": ("menu_delete", "edit"),
    "Select All": ("menu_select_all", "edit"),
    "Minimize": ("menu_minimize", "window"),
}
_GROUP_BY_ORDER: dict[int, str] = {order: name for name, order in _GROUP_ORDER.items()}

_PAGES: tuple[tuple[str, str], ...] = (
    ("clones", "1"),
    ("sources", "2"),
    ("environments", "3"),
    ("recipes", "4"),
    ("probe", "5"),
    ("doctor", "6"),
    ("logs", "7"),
    ("settings", "8"),
)


def localized_groups() -> dict[str, Group]:
    """Build fresh localized groups (APP keeps "*" so AppKit shows the app name)."""
    groups = {"app": Group("*", order=_GROUP_ORDER["app"])}
    for name, label_key in _GROUP_LABEL_KEYS.items():
        groups[name] = Group(t(label_key), order=_GROUP_ORDER[name])
    return groups


def _tag(command: Command | None, key: str, group: str) -> Command | None:
    if command is not None:
        command._twinspace_menu_key = key
        command._twinspace_menu_group = group
    return command


def _resolve_command(cmd: Command, app: Any) -> tuple[str | None, str | None]:
    """Resolve a command's i18n key and group name, tagging it for future switches."""
    key = getattr(cmd, "_twinspace_menu_key", None)
    group = getattr(cmd, "_twinspace_menu_group", None)
    if key and group:
        return key, group

    if cmd.id in _STANDARD_BY_ID:
        key, group = _STANDARD_BY_ID[cmd.id]
    elif cmd.text == f"Hide {app.formal_name}":
        key, group = "menu_hide_app", "app"
    elif cmd.text in _STANDARD_BY_TEXT:
        key, group = _STANDARD_BY_TEXT[cmd.text]
    else:
        group = _GROUP_BY_ORDER.get(cmd.group.order)
        return None, group

    _tag(cmd, key, group)
    return key, group


def localize_menus(app: Any) -> None:
    """Rebind every registered command to localized text and groups, then rebuild."""
    groups = localized_groups()
    for cmd in list(app.commands._commands.values()):
        key, group = _resolve_command(cmd, app)
        if key:
            cmd.text = t(key, app=app.formal_name)
        if group:
            cmd.group = groups[group]
    impl = getattr(app, "_impl", None)
    if impl is not None and hasattr(impl, "create_menus"):
        impl.create_menus()


def register_app_commands(app: Any) -> list[Command]:
    """Install TwinSpace's menu commands into the standard macOS groups."""
    commands: list[Command] = []

    preferences = Command.standard(
        app,
        Command.PREFERENCES,
        action=lambda widget: app.sidebar.select_item("settings"),
    )
    if preferences is not None:
        commands.append(_tag(preferences, "menu_preferences", "app"))

    commands.extend(
        [
            _tag(
                Command(
                    app.action_new_clone,
                    t("menu_new_clone"),
                    shortcut=Key.MOD_1 + "n",
                    group=Group.FILE,
                    section=0,
                    order=0,
                ),
                "menu_new_clone",
                "file",
            ),
            _tag(
                Command(
                    app.action_refresh_current,
                    t("menu_refresh"),
                    shortcut=Key.MOD_1 + "r",
                    group=Group.VIEW,
                    section=0,
                    order=1,
                ),
                "menu_refresh",
                "view",
            ),
            _tag(
                Command(
                    app.cmd_focus_search,
                    t("menu_focus_search"),
                    shortcut=Key.MOD_1 + "f",
                    group=Group.VIEW,
                    section=0,
                    order=2,
                ),
                "menu_focus_search",
                "view",
            ),
            _tag(
                Command(
                    app.cmd_quick_launch,
                    t("menu_quick_launch"),
                    shortcut=Key.MOD_1 + "k",
                    group=Group.VIEW,
                    section=0,
                    order=3,
                ),
                "menu_quick_launch",
                "view",
            ),
        ]
    )

    for order, (page, digit) in enumerate(_PAGES, start=1):
        key = f"nav_{page}"
        commands.append(
            _tag(
                Command(
                    lambda widget, name=page: app.sidebar.select_item(name),
                    t(key),
                    shortcut=Key.MOD_1 + digit,
                    group=Group.VIEW,
                    section=1,
                    order=order,
                ),
                key,
                "view",
            )
        )

    for command in commands:
        if command is not None:
            app.commands.add(command)
    localize_menus(app)
    return [cmd for cmd in commands if cmd is not None]
