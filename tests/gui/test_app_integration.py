from pathlib import Path
from unittest.mock import AsyncMock, MagicMock, patch

from twinspace.gui.app import TwinSpaceApp, set_macos_dock_icon, set_macos_dock_visible


def test_app_creation_and_routing():
    app = TwinSpaceApp("TwinSpace", "com.twinspace.app")
    app.startup()

    assert app.main_window is not None
    # Landing page and the log listener build eagerly; the rest are lazy.
    assert app.clone_view is not None
    assert app.logs_view is not None
    assert app.environment_view is None

    # Test route switching (each visit lazily builds its view)
    app.switch_view("sources")
    assert app.current_view_name == "sources"
    assert app.source_apps_view is not None

    app.switch_view("environments")
    assert app.current_view_name == "environments"
    assert app.environment_view is not None
    assert app.environment_view.top_bar.btn_action is not None
    assert app.environment_view.top_bar.btn_action.text

    app.switch_view("recipes")
    assert app.current_view_name == "recipes"
    assert app.recipe_view is not None

    app.switch_view("probe")
    assert app.current_view_name == "probe"
    assert app.probe_view is not None

    app.switch_view("doctor")
    assert app.current_view_name == "doctor"
    assert app.doctor_view is not None

    app.switch_view("logs")
    assert app.current_view_name == "logs"

    app.switch_view("settings")
    assert app.current_view_name == "settings"
    assert app.settings_view is not None

    app.switch_view("clones")
    assert app.current_view_name == "clones"


def test_set_macos_dock_icon_safe():
    res = set_macos_dock_icon(None)
    assert isinstance(res, bool)


def test_set_macos_dock_icon_with_mock():
    with patch("toga_cocoa.libs.appkit.NSApplication") as mock_app, \
         patch("toga_cocoa.libs.appkit.NSImage") as mock_img:
        mock_ns_img = MagicMock()
        mock_img.alloc.return_value.initWithContentsOfFile_.return_value = mock_ns_img

        test_path = Path("resource/images/logo.png").resolve()
        success = set_macos_dock_icon(test_path)
        assert success is True
        mock_app.sharedApplication.setApplicationIconImage_.assert_called_once_with(mock_ns_img)


def test_set_macos_dock_visible_mac_and_fallback():
    with patch("twinspace.gui.app.sys.platform", "linux"):
        assert set_macos_dock_visible(True) is False
        assert set_macos_dock_visible(False) is False

    with patch("twinspace.gui.app.sys.platform", "darwin"), \
         patch("toga_cocoa.libs.appkit.NSApplication") as mock_app, \
         patch("twinspace.gui.app.set_macos_dock_icon") as mock_set_icon:
        mock_nsapp = MagicMock()
        mock_app.sharedApplication = mock_nsapp

        # Test hide dock icon (Accessory = 1)
        res_hide = set_macos_dock_visible(False)
        assert res_hide is True
        mock_nsapp.setActivationPolicy_.assert_called_with(1)

        # Test show dock icon (Regular = 0)
        res_show = set_macos_dock_visible(True)
        assert res_show is True
        mock_nsapp.setActivationPolicy_.assert_called_with(0)
        mock_set_icon.assert_called_once()


def test_build_app_has_icon():
    from twinspace.gui import build_app
    app = build_app()
    assert app.icon is not None


def test_app_tray_service_initialized_and_enabled(tmp_path, monkeypatch):
    from twinspace.core import config
    from twinspace.core.config import set_config_value

    test_cfg_file = tmp_path / "config.yaml"
    monkeypatch.setattr(config, "DEFAULT_CONFIG_FILE", test_cfg_file)
    monkeypatch.setattr(config, "DEFAULT_TWINSPACE_DIR", tmp_path)

    set_config_value("minimize_to_tray", True)
    with patch("twinspace.gui.services.tray_service.TrayService.enable") as mock_enable:
        app = TwinSpaceApp("TwinSpace", "com.twinspace.app")
        app.startup()
        assert hasattr(app, "tray_service")
        assert app.tray_service is not None
        mock_enable.assert_called_once()


def test_app_show_main_window_and_exit():
    app = TwinSpaceApp("TwinSpace", "com.twinspace.app")
    app.startup()

    with patch("twinspace.gui.app.set_macos_dock_visible") as mock_dock_vis:
        # show_main_window should restore dock icon
        app.show_main_window()
        assert app.main_window.visible
        mock_dock_vis.assert_called_with(True)

    with patch.object(app.tray_service, "disable") as mock_disable, \
         patch("twinspace.gui.app.set_macos_dock_visible") as mock_dock_vis, \
         patch.object(app, "exit") as mock_exit:
        app.exit_application()
        # _is_exiting must be set before exit() is called
        assert app._is_exiting is True
        mock_disable.assert_called_once()
        # set_macos_dock_visible(True) must NOT be called from exit_application:
        # restoring the Dock activation policy before loop.stop() can cause the run
        # loop to process extra events that prevent the exit from completing.
        mock_dock_vis.assert_not_called()
        mock_exit.assert_called_once()


def test_app_window_close_and_hide_with_tray(tmp_path, monkeypatch):
    from twinspace.core import config
    from twinspace.core.config import set_config_value

    test_cfg_file = tmp_path / "config.yaml"
    monkeypatch.setattr(config, "DEFAULT_CONFIG_FILE", test_cfg_file)
    monkeypatch.setattr(config, "DEFAULT_TWINSPACE_DIR", tmp_path)
    set_config_value("minimize_to_tray", True)

    app = TwinSpaceApp("TwinSpace", "com.twinspace.app")
    app.startup()

    # When tray is enabled, close handler should return False and hide dock icon
    with patch.object(app.tray_service, "_is_enabled", True), \
         patch("twinspace.gui.app.set_macos_dock_visible") as mock_dock_vis:
        res = app._on_window_close(app.main_window)
        assert res is False
        mock_dock_vis.assert_called_once_with(False)

    # When tray is disabled, close handler returns True and does not hide dock icon
    with patch.object(app.tray_service, "_is_enabled", False), \
         patch("twinspace.gui.app.set_macos_dock_visible") as mock_dock_vis:
        res = app._on_window_close(app.main_window)
        assert res is True
        mock_dock_vis.assert_not_called()


def test_app_window_hide_dock_visibility(tmp_path, monkeypatch):
    from twinspace.core import config
    from twinspace.core.config import set_config_value

    test_cfg_file = tmp_path / "config.yaml"
    monkeypatch.setattr(config, "DEFAULT_CONFIG_FILE", test_cfg_file)
    monkeypatch.setattr(config, "DEFAULT_TWINSPACE_DIR", tmp_path)
    set_config_value("minimize_to_tray", True)

    app = TwinSpaceApp("TwinSpace", "com.twinspace.app")
    app.startup()

    # When tray is enabled, hide handler hides dock icon
    with patch.object(app.tray_service, "_is_enabled", True), \
         patch("twinspace.gui.app.set_macos_dock_visible") as mock_dock_vis:
        app._on_window_hide(app.main_window)
        mock_dock_vis.assert_called_once_with(False)

    # When tray is disabled, hide handler does not alter dock icon
    with patch.object(app.tray_service, "_is_enabled", False), \
         patch("twinspace.gui.app.set_macos_dock_visible") as mock_dock_vis:
        app._on_window_hide(app.main_window)
        mock_dock_vis.assert_not_called()


def test_app_show_main_window_restores_from_hidden_or_minimized():
    app = TwinSpaceApp("TwinSpace", "com.twinspace.app")
    app.startup()

    # Simulate hidden window
    native = getattr(getattr(app.main_window, "_impl", None), "native", None)
    if native and hasattr(native, "orderOut_"):
        native.orderOut_(None)

    app.show_main_window()
    assert app.main_window.visible


def test_app_retranslate_ui_updates_tray():
    app = TwinSpaceApp("TwinSpace", "com.twinspace.app")
    app.startup()
    with patch.object(app.tray_service, "retranslate") as mock_retrans:
        app.retranslate_ui()
        mock_retrans.assert_called_once()


def test_app_on_exit_hook():
    app = TwinSpaceApp("TwinSpace", "com.twinspace.app")
    app.startup()
    assert app.on_exit == app._on_app_exit

    with patch.object(app.tray_service, "disable") as mock_disable, \
         patch("twinspace.gui.app.set_macos_dock_visible") as mock_dock_vis:
        ret = app._on_app_exit(app)
        assert ret is True
        mock_disable.assert_called_once()
        mock_dock_vis.assert_called_with(True)


def test_main_entry_clean_exit():
    from twinspace.gui import main
    mock_app = MagicMock()
    with patch("twinspace.gui.build_app", return_value=mock_app), \
         patch("os._exit") as mock_os_exit:
        main()
        mock_app.main_loop.assert_called_once()
        mock_os_exit.assert_called_once_with(0)


def test_app_version_and_metadata():
    from twinspace import __version__
    app = TwinSpaceApp()
    assert app.version == __version__
    assert app.author == "TwinSpace Contributors"
    assert app.app_name == "twinspace"
    assert app.description == "macOS App Cloning Engine"
    assert app.home_page == "https://github.com/nineaiyu/TwinSpace"


def test_app_show_about_dialog():
    from twinspace import __version__
    app = TwinSpaceApp()
    with patch.object(app._impl, "native") as mock_native:
        app.about()
        mock_native.orderFrontStandardAboutPanelWithOptions.assert_called_once()
        opts = mock_native.orderFrontStandardAboutPanelWithOptions.call_args[0][0]
        from toga_cocoa.libs import (
            NSAboutPanelOptionApplicationName,
            NSAboutPanelOptionApplicationVersion,
            NSAboutPanelOptionVersion,
        )
        assert str(opts[NSAboutPanelOptionApplicationName]) == "TwinSpace"
        assert str(opts[NSAboutPanelOptionApplicationVersion]) == __version__
        assert str(opts[NSAboutPanelOptionVersion]) == "1"
        assert "TwinSpace Contributors" in str(opts["Copyright"])


def test_startup_environment_check_redirects_on_missing():
    import asyncio
    async def _test():
        app = TwinSpaceApp("TwinSpace", "com.twinspace.app")
        app.startup()
        app.doctor_service.check_xcode_select_installed = AsyncMock(return_value=False)
        app.sidebar.select_item = MagicMock()

        await app._startup_environment_check()
        app.sidebar.select_item.assert_called_once_with("doctor")

    asyncio.run(_test())


def test_startup_environment_check_stays_on_normal():
    import asyncio
    async def _test():
        app = TwinSpaceApp("TwinSpace", "com.twinspace.app")
        app.startup()
        app.doctor_service.check_xcode_select_installed = AsyncMock(return_value=True)
        app.sidebar.select_item = MagicMock()

        await app._startup_environment_check()
        app.sidebar.select_item.assert_not_called()

    asyncio.run(_test())









def test_repaint_last_opened_only_fires_when_the_day_flips():
    from datetime import date

    from twinspace.core.timestamps import local_today

    app = TwinSpaceApp("TwinSpace", "com.twinspace.app")
    app.clone_view = MagicMock()

    # Same day as the painted captions: nothing to do.
    app._painted_date = local_today()
    app._repaint_last_opened_if_due()
    app.clone_view.repaint_last_opened.assert_not_called()

    # Views that were never built are skipped instead of crashing the poll.
    app.environment_view = None
    app._painted_date = date(2020, 1, 1)
    app._repaint_last_opened_if_due()

    app.clone_view.repaint_last_opened.assert_called_once()
    assert app._painted_date == local_today()


def test_last_opened_day_watch_polls_until_exiting():
    import asyncio

    async def _test():
        app = TwinSpaceApp("TwinSpace", "com.twinspace.app")
        app._LAST_OPENED_POLL_SECONDS = 0.01
        repaints = 0

        def _repaint():
            nonlocal repaints
            repaints += 1
            if repaints >= 3:
                app._is_exiting = True

        app._repaint_last_opened_if_due = _repaint
        await TwinSpaceApp._last_opened_day_watch(app)
        assert repaints == 3

    asyncio.run(_test())
