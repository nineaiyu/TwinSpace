"""Tests for the localized macOS menu bar."""

import toga
from toga.command import CommandSet

from twinspace.core.i18n import set_language
from twinspace.gui.menu import localize_menus, register_app_commands


def _app_with_menus():
    app = toga.App(
        formal_name="TwinSpace",
        app_id="com.twinspace.app",
        home_page="https://github.com/nineaiyu/TwinSpace",
    )
    # Match toga.App._startup: standard commands are installed before startup().
    app._create_standard_commands()
    app._impl.create_standard_commands()
    app.action_new_clone = lambda widget: None
    app.action_refresh_current = lambda widget: None
    app.cmd_focus_search = lambda widget: None
    app.cmd_quick_launch = lambda widget: None
    app.sidebar = type("Sidebar", (), {"select_item": lambda self, name: None})()
    return app


def _menu_map(app):
    menus: dict[str, list[toga.Command]] = {}
    for cmd in sorted(app.commands._commands.values(), key=lambda c: c.key):
        menus.setdefault(cmd.group.text, []).append(cmd)
    return menus


def test_menu_has_one_localized_group_per_macos_slot():
    set_language("zh")
    app = _app_with_menus()

    register_app_commands(app)
    menus = _menu_map(app)

    assert list(menus) == ["*", "文件", "编辑", "显示", "窗口", "帮助"]
    assert isinstance(app.commands, CommandSet)
    assert app.commands.on_change is None  # _startup installs it after startup()

    labels = {cmd.text for items in menus.values() for cmd in items}
    assert {"关于 TwinSpace", "设置…", "退出 TwinSpace", "新建分身", "最小化", "访问主页"} <= labels
    # No English-only Toga defaults remain next to the localized ones.
    assert not {"About TwinSpace", "Close", "Undo", "Minimize", "Visit homepage"} & labels


def test_menu_retranslates_in_place_without_duplicate_commands():
    set_language("zh")
    app = _app_with_menus()
    register_app_commands(app)
    commands_before = dict(app.commands._commands)

    set_language("en")
    localize_menus(app)
    menus = _menu_map(app)

    assert list(menus) == ["*", "File", "Edit", "View", "Window", "Help"]
    assert dict(app.commands._commands) == commands_before
    labels = {cmd.text for items in menus.values() for cmd in items}
    assert {"About TwinSpace", "Settings…", "Quit TwinSpace", "New Clone", "Minimize", "Visit Homepage"} <= labels
    assert not {"关于 TwinSpace", "新建分身", "文件", "窗口"} & labels


def test_menu_keeps_standard_actions_and_shortcuts():
    set_language("zh")
    app = _app_with_menus()
    register_app_commands(app)

    by_id = app.commands._commands
    assert by_id["about"].action is not None
    assert by_id["request_exit"].shortcut == toga.Key.MOD_1 + "q"
    assert by_id["preferences"].shortcut == toga.Key.MOD_1 + ","

    shortcuts = {cmd.text: cmd.shortcut for cmd in app.commands._commands.values()}
    assert shortcuts["新建分身"] == toga.Key.MOD_1 + "n"
    assert shortcuts["刷新"] == toga.Key.MOD_1 + "r"
    assert shortcuts["聚焦搜索"] == toga.Key.MOD_1 + "f"
    assert shortcuts["快速启动…"] == toga.Key.MOD_1 + "k"
    assert shortcuts["所有分身"] == toga.Key.MOD_1 + "1"
    assert shortcuts["全局设置"] == toga.Key.MOD_1 + "8"
