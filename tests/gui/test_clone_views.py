import asyncio
from unittest.mock import AsyncMock, MagicMock, patch

from twinspace.core.app_version import AppUpdate
from twinspace.core.state import CloneRecord
from twinspace.gui.services.clone_service import CloneService
from twinspace.gui.views.clone_list import CloneListView
from twinspace.gui.windows.clone_detail import CloneDetailWindow
from twinspace.gui.windows.clone_edit import CloneEditWindow


def test_clone_detail_window():
    record = CloneRecord(
        clone_name="WeChat2",
        source_app="WeChat",
        source_path="/Applications/WeChat.app",
        bundle_id="com.tencent.xinWeChat",
        strategy="hard_clone",
        dest_path="/Users/test/Applications/WeChat2.app",
        data_dir="/Users/test/TwinSpace/Data/WeChat2",
        created_at="2026-08-19T20:00:00Z",
        proxy_enabled=True,
        proxy_summary="http://127.0.0.1:7890",
        new_bundle_id="com.tencent.xinWeChat.clone1",
    )
    window = CloneDetailWindow(record=record)
    assert window.label_clone_name.text == "WeChat2"
    assert "com.tencent.xinWeChat" in window.label_bundle_id.text
    assert "http://127.0.0.1:7890" in window.label_proxy.text


def test_clone_edit_window_save():
    record = CloneRecord(
        clone_name="WeChat2",
        source_app="WeChat",
        source_path="/Applications/WeChat.app",
        bundle_id="com.tencent.xinWeChat",
        strategy="hard_clone",
        dest_path="/Users/test/Applications/WeChat2.app",
        data_dir="/Users/test/TwinSpace/Data/WeChat2",
        created_at="2026-08-19T20:00:00Z",
        proxy_enabled=False,
        proxy_summary="",
        new_bundle_id="com.tencent.xinWeChat.clone1",
    )
    on_save = AsyncMock()
    window = CloneEditWindow(record=record, on_save=on_save)

    window.switch_proxy.value = True
    window.select_proxy_type.value = "socks5"
    window.input_proxy_host.value = "127.0.0.1"
    window.input_proxy_port.value = "1080"

    updated = window.get_updated_record()
    assert updated.proxy_enabled is True
    assert "socks5://127.0.0.1:1080" in updated.proxy_summary


def test_clone_edit_window_proxy_auth_keychain_lifecycle():
    from twinspace.core.keychain import (
        clear_mock_storage,
        get_clone_proxy_password,
        set_mock_mode,
    )

    set_mock_mode(True)
    clear_mock_storage()

    record = CloneRecord(
        clone_name="AuthClone",
        source_app="Slack",
        source_path="/Applications/Slack.app",
        bundle_id="com.tinyspeck.slackmacgap",
        strategy="soft_clone",
        dest_path="/Applications/AuthClone.app",
        data_dir="/Data/AuthClone",
        created_at="2026-08-18T00:00:00Z",
        proxy_enabled=True,
        proxy_summary="http://127.0.0.1:7890",
    )
    window = CloneEditWindow(record=record)
    assert window.switch_proxy.value is True
    assert window.switch_proxy_auth.value is False

    # Enable auth and enter credentials
    window.switch_proxy_auth.value = True
    window.input_proxy_user.value = "admin_user"
    window.input_proxy_pass.value = "secret_pass_999"

    updated = window.get_updated_record()
    assert updated.proxy_enabled is True
    # proxy_summary should contain username but NOT password
    assert updated.proxy_summary == "http://admin_user@127.0.0.1:7890"
    # Password must be in Keychain
    assert get_clone_proxy_password("AuthClone") == "secret_pass_999"

    # Re-opening CloneEditWindow with updated record should prefill password from Keychain
    window2 = CloneEditWindow(record=updated)
    assert window2.switch_proxy.value is True
    assert window2.switch_proxy_auth.value is True
    assert window2.input_proxy_user.value == "admin_user"
    assert window2.input_proxy_pass.value == "secret_pass_999"

    # Disable proxy auth and save -> password should be deleted from Keychain
    window2.switch_proxy_auth.value = False
    updated2 = window2.get_updated_record()
    assert updated2.proxy_summary == "http://127.0.0.1:7890"
    assert get_clone_proxy_password("AuthClone") is None


def test_clone_edit_window_validation_and_credential_changed():
    async def _test():
        from twinspace.core.keychain import clear_mock_storage, set_mock_mode
        set_mock_mode(True)
        clear_mock_storage()

        record = CloneRecord(
            clone_name="ValClone",
            source_app="Slack",
            source_path="/Applications/Slack.app",
            bundle_id="com.tinyspeck.slackmacgap",
            strategy="soft_clone",
            dest_path="/Applications/ValClone.app",
            data_dir="/Data/ValClone",
            created_at="2026-08-18T00:00:00Z",
            proxy_enabled=True,
            proxy_summary="http://127.0.0.1:7890",
        )
        window = CloneEditWindow(record=record)
        window.error_dialog = AsyncMock()
        window.close = MagicMock()

        # Case 1: Invalid port (non-integer or out of range)
        window.input_proxy_port.value = "99999"
        await window.on_save_press(None)
        window.error_dialog.assert_awaited_once()
        assert window.close.call_count == 0

        # Case 2: Invalid credential character (e.g. space or quote)
        window.error_dialog.reset_mock()
        window.input_proxy_port.value = "8080"
        window.switch_proxy_auth.value = True
        window.input_proxy_user.value = "bad user name"
        await window.on_save_press(None)
        window.error_dialog.assert_awaited_once()
        assert window.close.call_count == 0

        # Case 3: Valid credentials and save callback
        window.error_dialog.reset_mock()
        window.input_proxy_user.value = "good_user"
        window.input_proxy_pass.value = "secret123"
        saved = []
        async def mock_save(rec):
            saved.append(rec)
        window.on_save_callback = mock_save
        await window.on_save_press(None)
        window.error_dialog.assert_not_awaited()
        window.close.assert_called_once()
        assert len(saved) == 1
        assert window.credential_changed is True

    asyncio.run(_test())



def test_clone_list_view_refresh(tmp_path):
    async def _test():
        state_file = tmp_path / "clones.yaml"
        service = CloneService(state_file=state_file)
        record = CloneRecord(
            clone_name="TG2",
            source_app="Telegram",
            source_path="/Applications/Telegram.app",
            bundle_id="ru.keepcoder.Telegram",
            strategy="hard_clone",
            dest_path=str(tmp_path / "TG2.app"),
            data_dir=str(tmp_path / "data"),
            created_at="2026-08-19T00:00:00Z",
        )
        service.state_manager.add(record)

        view = CloneListView(clone_service=service)
        await view.refresh_clones()
        assert len(view._raw_clones) == 1
        assert view.view_mode == "list"
        assert len(view.table.data) == 1

        # Toggle to grid mode
        view.on_view_mode_changed("grid")
        assert view.view_mode == "grid"

        # Search filter (on_search_query_changed debounces; drive the sync path)
        def _search(value: str):
            view.on_search_query_changed(value)
            if view._search_debounce is not None:
                view._search_debounce.cancel()
                view._search_debounce = None
            view._apply_filter()

        _search("NotMatching")
        assert len(view._filtered_clones) == 0

        _search("TG")
        assert len(view._filtered_clones) == 1

        # Clear search and test strategy filter
        _search("")
        view.on_filter_changed(view.filter_soft)
        assert len(view._filtered_clones) == 0

        view.on_filter_changed(view.filter_hard)
        assert len(view._filtered_clones) == 1

        # Sort
        view.on_sort_changed(view.sort_name)
        assert len(view._filtered_clones) == 1

        # Table selection enables open_dir button
        with patch.object(view, "get_selected_record", return_value=record):
            view.on_table_select(view.table)
            assert view.btn_launch_table.enabled is True
            assert view.btn_open_dir_table.enabled is True

        # Deselect disables open_dir button
        with patch.object(view, "get_selected_record", return_value=None):
            view.on_table_select(view.table)
            assert view.btn_launch_table.enabled is False
            assert view.btn_open_dir_table.enabled is False

        # Test on_open_clone_dir when file exists
        (tmp_path / "TG2.app").mkdir(exist_ok=True)
        with patch("subprocess.Popen") as mock_popen:
            await view.on_open_clone_dir(record)
            mock_popen.assert_called_once_with(["open", "-R", str(tmp_path / "TG2.app")])

        # Test on_update_clone with busy lock guard
        with patch.object(service, "update_clone", new_callable=AsyncMock) as mock_up:
            await view.on_update_clone(record)
            mock_up.assert_awaited_once_with("TG2")

        # When already busy, on_update_clone should no-op
        view._busy_clones.add("TG2")
        with patch.object(service, "update_clone", new_callable=AsyncMock) as mock_up:
            await view.on_update_clone(record)
            mock_up.assert_not_awaited()
        view._busy_clones.clear()

        # Test double-click (on_activate) on table row launches the clone
        with patch.object(view, "on_launch_clone", new_callable=AsyncMock) as mock_launch:
            await view.on_table_activate(view.table, row=view.table.data[0])
            mock_launch.assert_awaited_once_with(record)

    asyncio.run(_test())


def test_clone_list_view_table_header_sort():
    view = CloneListView()
    view._raw_clones = [
        CloneRecord(clone_name="Beta", source_app="App2", source_path="/Applications/App2.app", bundle_id="b.app", strategy="soft_clone", dest_path="/p2", data_dir="/d2", created_at="2026-08-20T10:00:00"),
        CloneRecord(clone_name="Alpha", source_app="App1", source_path="/Applications/App1.app", bundle_id="a.app", strategy="hard_clone", dest_path="/p1", data_dir="/d1", created_at="2026-08-21T10:00:00"),
    ]
    view._apply_filter()

    # Sort column 0 (Name) ASC
    view.on_table_header_sort(0, view.table.columns[0], ascending=True)
    assert [r.clone_name for r in view._filtered_clones] == ["Alpha", "Beta"]
    assert view.top_bar.select_sort.value == view.sort_name

    # Sort column 0 (Name) DESC
    view.on_table_header_sort(0, view.table.columns[0], ascending=False)
    assert [r.clone_name for r in view._filtered_clones] == ["Beta", "Alpha"]

    # Sort column 1 (Source App) ASC
    view.on_table_header_sort(1, view.table.columns[1], ascending=True)
    assert [r.source_app for r in view._filtered_clones] == ["App1", "App2"]

    # Sort column 3 (Strategy) ASC
    view.on_table_header_sort(3, view.table.columns[3], ascending=True)
    assert [r.strategy for r in view._filtered_clones] == ["hard_clone", "soft_clone"]

    # Sort column 5 (Notes) ASC — both empty, order preserved
    view.on_table_header_sort(5, view.table.columns[5], ascending=True)
    assert len(view._filtered_clones) == 2  # no crash, stable

    # Sort column 6 (Created At) DESC
    view.on_table_header_sort(6, view.table.columns[6], ascending=False)
    assert [r.clone_name for r in view._filtered_clones] == ["Alpha", "Beta"]
    assert view.top_bar.select_sort.value == view.sort_newest

    # Sort column 6 (Created At) ASC
    view.on_table_header_sort(6, view.table.columns[6], ascending=True)
    assert [r.clone_name for r in view._filtered_clones] == ["Beta", "Alpha"]
    assert view.top_bar.select_sort.value == view.sort_oldest


def test_clone_list_view_multi_selection():
    view = CloneListView()
    r1 = CloneRecord(clone_name="App1", source_app="A1", source_path="/p1", bundle_id="b1", strategy="hard_clone", dest_path="/d1", data_dir="/data1", created_at="2026-08-20T10:00:00")
    r2 = CloneRecord(clone_name="App2", source_app="A2", source_path="/p2", bundle_id="b2", strategy="soft_clone", dest_path="/d2", data_dir="/data2", created_at="2026-08-20T11:00:00")
    view._filtered_clones = [r1, r2]

    # Case 1: 0 items selected
    with patch.object(view, "get_selected_records", return_value=[]):
        view.on_table_select(view.table)
        assert view.btn_launch_table.enabled is False
        assert view.btn_open_dir_table.enabled is False
        assert view.btn_update_table.enabled is False
        assert view.btn_edit_table.enabled is False
        assert view.btn_detail_table.enabled is False
        assert view.btn_delete_table.enabled is False

    # Case 2: 1 item selected
    with patch.object(view, "get_selected_records", return_value=[r1]):
        view.on_table_select(view.table)
        assert view.btn_launch_table.enabled is True
        assert view.btn_open_dir_table.enabled is True
        assert view.btn_update_table.enabled is True
        assert view.btn_edit_table.enabled is True
        assert view.btn_detail_table.enabled is True
        assert view.btn_delete_table.enabled is True
        assert "(" not in view.btn_update_table.text

    # Case 3: 2 items selected (Multi-select → batch open/close/update/delete)
    with patch.object(view, "get_selected_records", return_value=[r1, r2]):
        view.on_table_select(view.table)
        assert view.btn_launch_table.enabled is True
        assert view.btn_close_table.enabled is True
        assert view.btn_open_dir_table.enabled is False
        assert view.btn_edit_table.enabled is False
        assert view.btn_detail_table.enabled is False
        assert view.btn_update_table.enabled is True
        assert view.btn_delete_table.enabled is True
        assert "2" in view.btn_launch_table.text
        assert "2" in view.btn_close_table.text
        assert "2" in view.btn_update_table.text
        assert "2" in view.btn_delete_table.text


def test_clone_list_view_get_selected_records_parsing():
    view = CloneListView()
    r1 = CloneRecord(clone_name="App1", source_app="A1", source_path="/p1", bundle_id="b1", strategy="hard_clone", dest_path="/d1", data_dir="/data1", created_at="2026-08-20T10:00:00")
    r2 = CloneRecord(clone_name="App2", source_app="A2", source_path="/p2", bundle_id="b2", strategy="soft_clone", dest_path="/d2", data_dir="/data2", created_at="2026-08-20T11:00:00")
    view._filtered_clones = [r1, r2]

    # None selection
    assert view.get_selected_records(None) == []

    # Single tuple
    assert view.get_selected_records(("App1", "A1", "hard_clone")) == [r1]

    # Multiple tuples / list
    assert view.get_selected_records([("App1",), ("App2",)]) == [r1, r2]

    # Single Row object mock
    mock_row1 = MagicMock()
    mock_row1.Name = "App1"
    mock_row2 = MagicMock()
    mock_row2.clone_name = "App2"
    assert view.get_selected_records([mock_row1, mock_row2]) == [r1, r2]


def test_clone_list_view_batch_update_flow(tmp_path):
    async def _test():
        state_file = tmp_path / "clones.yaml"
        service = CloneService(state_file=state_file)
        r1 = CloneRecord(clone_name="A1", source_app="App1", source_path="/p1", bundle_id="b1", strategy="hard_clone", dest_path="/d1", data_dir="/data1", created_at="2026-08-20T10:00:00")
        r2 = CloneRecord(clone_name="A2", source_app="App2", source_path="/p2", bundle_id="b2", strategy="soft_clone", dest_path="/d2", data_dir="/data2", created_at="2026-08-20T11:00:00")
        service.state_manager.add(r1)
        service.state_manager.add(r2)

        view = CloneListView(clone_service=service)
        await view.refresh_clones()

        with patch.object(service, "update_clone", new_callable=AsyncMock) as mock_up:
            await view.on_update_clone([r1, r2])
            assert mock_up.await_count == 2
            mock_up.assert_any_await("A1")
            mock_up.assert_any_await("A2")

    asyncio.run(_test())


def test_clone_list_view_batch_delete_flow(tmp_path):
    async def _test():
        state_file = tmp_path / "clones.yaml"
        service = CloneService(state_file=state_file)
        r1 = CloneRecord(clone_name="A1", source_app="App1", source_path="/p1", bundle_id="b1", strategy="hard_clone", dest_path="/d1", data_dir="/data1", created_at="2026-08-20T10:00:00")
        r2 = CloneRecord(clone_name="A2", source_app="App2", source_path="/p2", bundle_id="b2", strategy="soft_clone", dest_path="/d2", data_dir="/data2", created_at="2026-08-20T11:00:00")
        service.state_manager.add(r1)
        service.state_manager.add(r2)

        view = CloneListView(clone_service=service)
        mock_app = MagicMock()
        mock_win = MagicMock()
        mock_win.confirm_dialog = AsyncMock(side_effect=[True, True])
        mock_app.main_window = mock_win
        view.app_instance = mock_app
        await view.refresh_clones()

        with patch.object(service, "remove_clone", new_callable=AsyncMock) as mock_rm:
            await view.on_delete_clone([r1, r2])
            assert mock_rm.await_count == 2
            mock_rm.assert_any_await("A1", with_data=True)
            mock_rm.assert_any_await("A2", with_data=True)

    asyncio.run(_test())





def test_clone_list_view_shows_and_updates_last_opened(tmp_path):
    async def _test():
        from datetime import datetime

        from twinspace.core.i18n import t
        from twinspace.gui.components.clone_card import CloneCard

        service = CloneService(state_file=tmp_path / "clones.yaml")
        stamp = datetime.now().astimezone().replace(hour=5, minute=30).isoformat()
        record = CloneRecord(
            clone_name="TG2",
            source_app="Telegram",
            source_path="/Applications/Telegram.app",
            bundle_id="ru.keepcoder.Telegram",
            strategy="hard_clone",
            dest_path=str(tmp_path / "TG2.app"),
            data_dir=str(tmp_path / "data"),
            created_at="2026-08-19T00:00:00Z",
            last_opened_at=stamp,
        )
        service.state_manager.add(record)

        view = CloneListView(clone_service=service)
        await view.refresh_clones()

        assert view.table.columns[7].heading == t("list_col_last_opened")
        assert "5:30" in view.table.data[0].last_opened

        later = datetime.now().astimezone().replace(hour=9, minute=15).isoformat()
        view._apply_last_opened("TG2", later)

        assert view._filtered_clones[0].last_opened_at == later
        assert "9:15" in view.table.data[0].last_opened

        view.on_view_mode_changed("grid")
        cards = [
            child
            for row in view.grid_box.children
            for child in row.children
            if isinstance(child, CloneCard)
        ]
        assert cards and "9:15" in cards[0].last_opened_label.text

    asyncio.run(_test())


def test_clone_list_exposes_environment_column_and_filter():
    from twinspace.core.i18n import t

    view = CloneListView()
    view._raw_clones = [
        CloneRecord(
            clone_name="EnvOne",
            source_app="ZCode",
            source_path="/Applications/ZCode.app",
            bundle_id="dev.zcode.app",
            strategy="hard_clone",
            dest_path="/p1",
            data_dir="/d1",
            created_at="2026-08-20T10:00:00",
            env_group="phone1",
        ),
        CloneRecord(
            clone_name="EnvTwo",
            source_app="ZCode",
            source_path="/Applications/ZCode.app",
            bundle_id="dev.zcode.app",
            strategy="hard_clone",
            dest_path="/p2",
            data_dir="/d2",
            created_at="2026-08-21T10:00:00",
            env_group="phone2",
        ),
        CloneRecord(
            clone_name="Standalone",
            source_app="Other",
            source_path="/Applications/Other.app",
            bundle_id="com.example.other",
            strategy="hard_clone",
            dest_path="/p3",
            data_dir="/d3",
            created_at="2026-08-22T10:00:00",
        ),
    ]
    view._sync_env_filters()

    assert view.table.columns[2].heading == t("list_col_env")
    assert set(view._env_filter_labels.values()) == {"phone1", "phone2"}

    label = next(key for key, value in view._env_filter_labels.items() if value == "phone1")
    view.on_filter_changed(label)
    assert [record.clone_name for record in view._filtered_clones] == ["EnvOne"]
    assert view.table.data[0].environment == "phone1"

    view.on_filter_changed(view.filter_all)
    assert len(view._filtered_clones) == 3


def test_version_column_flags_pending_updates():
    from twinspace.core.app_version import AppUpdate
    from twinspace.core.i18n import t

    view = CloneListView()
    record = CloneRecord(
        clone_name="App1",
        source_app="A1",
        source_path="/p1",
        bundle_id="b1",
        strategy="hard_clone",
        dest_path="/d1",
        data_dir="/data1",
        created_at="2026-08-20T10:00:00",
    )
    view._filtered_clones = [record]
    view._update_status = {"App1": AppUpdate(current="1.0", latest="2.0", needs_update=True)}
    view._render_current_view()

    assert view.table.columns[8].heading == t("list_col_version")
    cell = view.table.data[0].version
    assert cell.startswith("⬆")
    assert "1.0" in cell and "2.0" in cell


def test_version_column_flags_a_source_rollback():
    from twinspace.core.app_version import AppUpdate

    view = CloneListView()
    record = CloneRecord(
        clone_name="App1",
        source_app="A1",
        source_path="/p1",
        bundle_id="b1",
        strategy="hard_clone",
        dest_path="/d1",
        data_dir="/data1",
        created_at="2026-08-20T10:00:00",
    )
    view._filtered_clones = [record]
    view._update_status = {
        "App1": AppUpdate(
            current="3.4.14",
            latest="3.4.13",
            needs_update=False,
            needs_downgrade=True,
        )
    }
    view._render_current_view()

    cell = view.table.data[0].version
    assert cell.startswith("⬇")
    assert "3.4.14" in cell and "3.4.13" in cell


def test_batch_open_and_close_selected_clones(tmp_path):
    async def _test():
        service = CloneService(state_file=tmp_path / "clones.yaml")
        records = [
            CloneRecord(
                clone_name=name,
                source_app="App",
                source_path=f"/Applications/{name}.app",
                bundle_id=f"b.{name}",
                strategy="hard_clone",
                dest_path=str(tmp_path / f"{name}.app"),
                data_dir=str(tmp_path / f"{name}.data"),
                created_at="2026-08-20T10:00:00",
            )
            for name in ("A1", "A2")
        ]
        for record in records:
            service.state_manager.add(record)
            (tmp_path / f"{record.clone_name}.app").mkdir()

        view = CloneListView(clone_service=service)
        await view.refresh_clones()
        view._record_opened = AsyncMock()
        view._selected_names = {"A1", "A2"}

        with patch("twinspace.gui.views.clone_list.subprocess.Popen") as popen:
            await view.on_open_selected()
        assert popen.call_count == 2
        assert popen.call_args_list[0].args[0][0] == "open"

        with patch(
            "twinspace.gui.views.clone_list.running_clone_names",
            return_value={"A1"},
        ), patch(
            "twinspace.gui.views.clone_list.quit_clone", return_value=True
        ) as quit_mock:
            await view.on_close_selected()
        quit_mock.assert_called_once_with(str(tmp_path / "A1.app"))

    asyncio.run(_test())


def test_grid_cards_support_a_multi_selection():
    from twinspace.gui import cocoa_events

    view = CloneListView()
    view._filtered_clones = [
        CloneRecord(
            clone_name="App1",
            source_app="A1",
            source_path="/p1",
            bundle_id="b1",
            strategy="hard_clone",
            dest_path="/d1",
            data_dir="/data1",
            created_at="2026-08-20T10:00:00",
        ),
        CloneRecord(
            clone_name="App2",
            source_app="A2",
            source_path="/p2",
            bundle_id="b2",
            strategy="soft_clone",
            dest_path="/d2",
            data_dir="/data2",
            created_at="2026-08-20T11:00:00",
        ),
    ]
    view.on_view_mode_changed("grid")
    assert [card.record.clone_name for card in view._grid_cards] == ["App1", "App2"]

    view._on_card_click("App1")
    assert view._selected_names == {"App1"}
    assert view._grid_cards[0].selected is True
    assert view._grid_cards[1].selected is False

    view._on_card_click("App2", cocoa_events.SELECT_TOGGLE)
    assert view._selected_names == {"App1", "App2"}
    # The grid has no batch bar; a selected card's menu carries the actions.
    assert not hasattr(view, "grid_selection_bar")
    keys = [entry.key for entry in view._card_batch_entries()]
    assert keys == [
        "card_batch_open",
        "card_batch_close",
        "card_batch_update",
        "card_batch_delete",
        "card_batch_clear",
    ]

    # ⇧-click extends from the anchor (App2) to App1.
    view._on_card_click("App1", cocoa_events.SELECT_EXTEND)
    assert view._selected_names == {"App1", "App2"}

    view.clear_selection()
    assert view._selected_names == set()
    assert all(card.selected is False for card in view._grid_cards)


def test_clone_edit_window_updates_display_name():
    record = CloneRecord(
        clone_name="WeChat2",
        source_app="WeChat",
        source_path="/Applications/WeChat.app",
        bundle_id="com.tencent.xinWeChat",
        strategy="hard_clone",
        dest_path="/Applications/WeChat2.app",
        data_dir="/Data/WeChat2",
        created_at="2026-08-19T20:00:00Z",
        new_bundle_id="com.tencent.xinWeChat.clone1",
    )
    window = CloneEditWindow(record=record)
    window.input_display_name.value = "Work WeChat"
    updated = window.get_updated_record()
    assert updated.display_name == "Work WeChat"
    assert window.identity.platform_uuid in window.label_identity_uuid.text


def test_clone_detail_window_shows_environment_device_identity():
    from twinspace.core.device_identity import identity_for_environment

    record = CloneRecord(
        clone_name="ZCode-phone1",
        source_app="ZCode",
        source_path="/Applications/ZCode.app",
        bundle_id="dev.zcode.app",
        strategy="hard_clone",
        dest_path="/Applications/ZCode-phone1.app",
        data_dir="/Data/Environments/phone1/ZCode-phone1",
        created_at="2026-08-19T20:00:00Z",
        new_bundle_id="dev.zcode.phone1",
        env_group="phone1",
        env_dir="/Data/Environments/phone1",
    )
    window = CloneDetailWindow(record=record)
    expected = identity_for_environment("phone1")

    assert window.identity.platform_uuid == expected.platform_uuid
    assert window.label_device_uuid.text == expected.platform_uuid
    assert window.label_device_hostname.text == expected.hostname
    assert window.label_env_group.text == "phone1"
    assert expected.platform_uuid in window.get_summary_text()
    assert expected.hostname in window.get_summary_text()


class _GridFakeMarquee:
    """Stand-in for the Cocoa rubber band overlay."""

    instances: list["_GridFakeMarquee"] = []

    def __init__(self, owner):
        self.rects: list[tuple[float, float, float, float]] = []
        self.closed = False
        _GridFakeMarquee.instances.append(self)

    def set_rect(self, rect) -> None:
        self.rects.append(rect)

    def close(self) -> None:
        self.closed = True


def _grid_view_with_frames(monkeypatch, names=("App1", "App2", "App3")):
    from twinspace.gui import cocoa_events

    view = CloneListView()
    view._filtered_clones = [
        CloneRecord(
            clone_name=name,
            source_app="A",
            source_path=f"/p{index}",
            bundle_id=f"b{index}",
            strategy="hard_clone",
            dest_path=f"/d{index}",
            data_dir=f"/data{index}",
            created_at="2026-08-20T10:00:00",
        )
        for index, name in enumerate(names)
    ]
    view.on_view_mode_changed("grid")
    frames = {
        name: (index * 300.0, 100.0, 280.0, 200.0)
        for index, name in enumerate(names)
    }

    def frame_of(widget):
        record = getattr(widget, "record", None)
        if record is not None and record.clone_name in frames:
            return frames[record.clone_name]
        # The scroll page covers everything the tests press on.
        return (0.0, 0.0, 2000.0, 900.0)

    monkeypatch.setattr(cocoa_events, "window_frame", frame_of)
    monkeypatch.setattr(cocoa_events, "Marquee", _GridFakeMarquee)
    _GridFakeMarquee.instances = []
    return view


def test_grid_marquee_selects_the_cards_inside_the_box(monkeypatch):
    from twinspace.gui import cocoa_events

    view = _grid_view_with_frames(monkeypatch)

    view._handle_card_drag(cocoa_events.GESTURE_BEGAN, (270.0, 150.0))
    view._handle_card_drag(cocoa_events.GESTURE_CHANGED, (620.0, 250.0))
    assert view._selected_names == {"App1", "App2", "App3"}
    assert _GridFakeMarquee.instances[0].closed is False

    view._handle_card_drag(cocoa_events.GESTURE_ENDED, (620.0, 250.0))
    assert _GridFakeMarquee.instances[0].closed is True
    assert view._click_suppressed is True


def test_grid_blank_click_clears_the_selection(monkeypatch):
    from twinspace.gui import cocoa_events

    view = _grid_view_with_frames(monkeypatch)
    view._on_card_click("App1")
    view._on_card_click("App2", cocoa_events.SELECT_TOGGLE)
    assert view._selected_names == {"App1", "App2"}

    view._handle_card_drag(cocoa_events.GESTURE_BEGAN, (1500.0, 40.0))
    view._handle_card_drag(cocoa_events.GESTURE_ENDED, (1500.0, 40.0))

    assert view._selected_names == set()


def test_grid_shortcuts_select_all_and_escape(monkeypatch):
    from twinspace.gui import cocoa_events

    view = _grid_view_with_frames(monkeypatch)

    assert view._handle_key("a", cocoa_events.COMMAND_MODIFIER) is True
    assert view._selected_names == {"App1", "App2", "App3"}

    assert view._handle_key("\x1b", 0) is True
    assert view._selected_names == set()


def test_list_mode_keys_select_all_but_skip_grid_esc(monkeypatch):
    from twinspace.gui import cocoa_events

    view = _grid_view_with_frames(monkeypatch)
    view.view_mode = "list"
    # ⌘A works in both modes (native table selection in list mode).
    assert view._handle_key("a", cocoa_events.COMMAND_MODIFIER) is True
    # Esc belongs to the grid; the native table handles its own keys.
    assert view._handle_key("\x1b", 0) is False


def test_selected_cards_expose_the_batch_menu(monkeypatch):
    from twinspace.gui import cocoa_events

    view = _grid_view_with_frames(monkeypatch)
    view._on_card_click("App1")
    # A single card passes through: it carries its own per-clone menu.
    assert view._card_menu_entries_at((150.0, 150.0)) == ()

    view._on_card_click("App2", cocoa_events.SELECT_TOGGLE)
    entries = view._card_menu_entries_at((150.0, 150.0))
    assert [entry.key for entry in entries] == [
        "card_batch_open",
        "card_batch_close",
        "card_batch_update",
        "card_batch_delete",
        "card_batch_clear",
    ]
    # Empty grid space keeps the select-all menu.
    assert view._card_menu_entries_at((1500.0, 40.0))[0].key == "select_all"


def test_table_rows_get_a_context_menu(monkeypatch):
    from twinspace.gui import cocoa_events

    view = _grid_view_with_frames(monkeypatch)
    view.view_mode = "list"
    monkeypatch.setattr(cocoa_events, "table_row_at", lambda table, location: 0)

    entries = {entry.key: entry for entry in view._card_menu_entries_at((100.0, 200.0))}
    assert set(entries) == {
        "launch",
        "open_dir",
        "open_data_dir",
        "update",
        "edit",
        "detail",
        "delete",
    }
    assert entries["delete"].enabled is True

    # A row belonging to the native multi-selection offers the batch menu.
    view._selected_names = {r.clone_name for r in view._filtered_clones}
    entries = [entry.key for entry in view._card_menu_entries_at((100.0, 200.0))]
    assert entries == [
        "card_batch_open",
        "card_batch_close",
        "card_batch_update",
        "card_batch_delete",
        "card_batch_clear",
    ]

    # Off any row the menu passes through.
    monkeypatch.setattr(cocoa_events, "table_row_at", lambda table, location: None)
    assert view._card_menu_entries_at((100.0, 200.0)) == ()


def test_table_menu_dispatches_to_the_clicked_record(monkeypatch):
    from twinspace.gui import cocoa_events

    view = _grid_view_with_frames(monkeypatch)
    view.view_mode = "list"
    monkeypatch.setattr(cocoa_events, "table_row_at", lambda table, location: 1)
    view._card_menu_entries_at((100.0, 200.0))

    view.on_delete_clone = MagicMock()
    view._handle_card_menu("delete")
    view.on_delete_clone.assert_called_once_with(view._filtered_clones[1])


def test_update_clone_confirms_and_skips_running(monkeypatch):
    from twinspace.gui import cocoa_events

    view = _grid_view_with_frames(monkeypatch)
    view.app_instance = MagicMock()
    view._running_clones = {"App2"}
    records = view._filtered_clones[:2]  # App1 idle, App2 running
    view.clone_service.update_clone = AsyncMock(return_value=records[0])
    view._refresh_clone_status = AsyncMock()
    view.refresh_clones = AsyncMock()
    messages: list[str] = []

    async def fake_confirm(window, title, message, ok_label, cancel_label):
        messages.append(message)
        return True

    monkeypatch.setattr(cocoa_events, "confirm_with_labels", fake_confirm)

    asyncio.run(view.on_update_clone(records))

    view.clone_service.update_clone.assert_awaited_once_with("App1")
    assert "App1" in messages[0]
    assert "App2" in messages[0]  # skipped-running note


def test_update_clone_cancelled_keeps_everything(monkeypatch):
    from twinspace.gui import cocoa_events

    view = _grid_view_with_frames(monkeypatch)
    view.app_instance = MagicMock()
    view.clone_service.update_clone = AsyncMock()
    view.refresh_clones = AsyncMock()

    async def fake_confirm(window, title, message, ok_label, cancel_label):
        return False

    monkeypatch.setattr(cocoa_events, "confirm_with_labels", fake_confirm)

    asyncio.run(view.on_update_clone(view._filtered_clones[:1]))

    view.clone_service.update_clone.assert_not_awaited()
    view.refresh_clones.assert_not_awaited()


def test_delete_clone_skips_running_clones(monkeypatch):
    view = _grid_view_with_frames(monkeypatch)
    view._running_clones = {"App1"}
    view.clone_service.remove_clone = AsyncMock(return_value=True)
    view.refresh_clones = AsyncMock()

    asyncio.run(view.on_delete_clone(view._filtered_clones[:1]))

    view.clone_service.remove_clone.assert_not_awaited()

    asyncio.run(view.on_delete_clone(view._filtered_clones[1:2]))

    view.clone_service.remove_clone.assert_awaited_once_with("App2", with_data=False)


def test_batch_delete_names_running_clones_as_skipped(monkeypatch):
    view = _grid_view_with_frames(monkeypatch)
    view._running_clones = {"App2"}
    view.app_instance = MagicMock()
    view.app_instance.main_window.confirm_dialog = AsyncMock(return_value=True)
    view.app_instance.main_window.error_dialog = AsyncMock()
    view.clone_service.remove_clone = AsyncMock(return_value=True)
    view.refresh_clones = AsyncMock()

    asyncio.run(view.on_delete_clone(view._filtered_clones[:2]))

    view.clone_service.remove_clone.assert_awaited_once_with("App1", with_data=True)
    message = view.app_instance.main_window.confirm_dialog.await_args_list[0].args[1]
    assert "App2" in message


def test_operation_captions_reach_the_grid_cards(monkeypatch):
    view = _grid_view_with_frames(monkeypatch)
    record = view._filtered_clones[0]
    view._refresh_clone_status = AsyncMock()
    view.refresh_clones = AsyncMock()
    seen: dict[str, str] = {}

    async def spy(name):
        seen["caption"] = view._grid_cards[0].label_running.text
        return record

    view.clone_service.update_clone = spy

    asyncio.run(view.on_update_clone([record]))

    assert "Updating" in seen["caption"]
    assert view._grid_cards[0].label_running.text == ""


def test_compute_sizes_reports_progress(monkeypatch):
    from twinspace.core.i18n import t

    view = _grid_view_with_frames(monkeypatch)
    view.view_mode = "list"
    view._raw_clones = list(view._filtered_clones)
    measured = iter(range(100, 100 + len(view._raw_clones)))
    monkeypatch.setattr(
        "twinspace.gui.views.clone_list.data_size", lambda path: next(measured)
    )

    asyncio.run(view._compute_sizes())

    assert view._sizes["App1"] == 100
    assert view.top_bar.btn_secondary.text == t("btn_compute_sizes")
    assert view.top_bar.btn_secondary.enabled is True


def test_clone_card_menu_greys_delete_while_running(toga_app):
    from twinspace.core.i18n import t
    from twinspace.gui.components.clone_card import CloneCard

    record = CloneRecord(
        clone_name="App1",
        source_app="A1",
        source_path="/p1",
        bundle_id="b1",
        strategy="hard_clone",
        dest_path="/d1",
        data_dir="/data1",
        created_at="2026-08-20T10:00:00",
    )
    card = CloneCard(record=record)

    entries = {entry.key: entry for entry in card._menu_entries()}
    assert "open_data_dir" in entries
    assert entries["delete"].enabled is True

    card.set_running(True)
    entries = {entry.key: entry for entry in card._menu_entries()}
    assert entries["delete"].enabled is False

    card.set_operation(t("card_status_updating"))
    assert card.label_running.text == t("card_status_updating")
    card.set_operation("")
    assert card.label_running.text == "● " + t("environment_running")  # still running

    card.set_running(False)
    card.set_operation(t("card_status_deleting"))
    card.set_operation("")
    assert card.label_running.text == ""


def _versioned_records() -> list[CloneRecord]:
    return [
        CloneRecord(
            clone_name=name,
            source_app="App",
            source_path="/Applications/App.app",
            bundle_id="com.example.app",
            strategy="hard_clone",
            dest_path=f"/Apps/{name}.app",
            data_dir=f"/Data/{name}",
            created_at="2026-08-20T10:00:00",
        )
        for name in ("Alpha", "Beta")
    ]


def test_repaint_clone_version_updates_only_the_finished_row():
    view = CloneListView()
    records = _versioned_records()
    view._raw_clones = records
    view._records_by_name = {record.clone_name: record for record in records}
    view._update_status = {
        record.clone_name: AppUpdate("1.0", "2.0", True) for record in records
    }
    view._apply_filter()
    assert view._version_cell(records[0]) == "⬆ 1.0 → 2.0"

    view._update_status["Alpha"] = AppUpdate("2.0", "2.0", False)
    view._repaint_clone_version("Alpha")

    assert view._version_cell(records[0]) == "2.0"
    assert view._version_cell(records[1]) == "⬆ 1.0 → 2.0"
    # The signature follows the painted state, so the next render is a no-op.
    assert view._render_signature == view._view_signature()
    name_accessor = view.table.columns[0].accessor
    version_accessor = view.table.columns[8].accessor
    versions = {
        getattr(row, name_accessor): getattr(row, version_accessor)
        for row in view.table.data
    }
    assert versions == {"Alpha": "2.0", "Beta": "⬆ 1.0 → 2.0"}


def test_repaint_clone_version_repaints_the_card_in_grid_mode():
    view = CloneListView()
    records = _versioned_records()
    view._raw_clones = records
    view._records_by_name = {record.clone_name: record for record in records}
    view._update_status = {
        record.clone_name: AppUpdate("1.0", "2.0", True) for record in records
    }
    view._apply_filter()
    view.on_view_mode_changed("grid")
    card = next(
        card for card in view._grid_cards if card.record.clone_name == "Alpha"
    )
    assert card.update_available is True

    view._update_status["Alpha"] = AppUpdate("2.0", "2.0", False)
    view._repaint_clone_version("Alpha")

    assert card.update_available is False
    assert card.label_update.text == ""
    assert view._render_signature == view._view_signature()


def test_repaint_last_opened_reformats_grid_cards():
    from datetime import datetime

    from twinspace.core.timestamps import format_last_opened

    view = CloneListView()
    stamp = datetime.now().astimezone().replace(hour=5, minute=30).isoformat()
    record = CloneRecord(
        clone_name="TG2",
        source_app="Telegram",
        source_path="/Applications/Telegram.app",
        bundle_id="ru.keepcoder.Telegram",
        strategy="hard_clone",
        dest_path="/Apps/TG2.app",
        data_dir="/Data/TG2",
        created_at="2026-08-19T00:00:00Z",
        last_opened_at=stamp,
    )
    view._raw_clones = [record]
    view._records_by_name = {record.clone_name: record}
    view._apply_filter()
    view.on_view_mode_changed("grid")
    card = view._grid_cards[0]

    # An app left open overnight keeps yesterday's frame of reference.
    card.last_opened_label.text = "stale"
    view.repaint_last_opened()

    assert card.last_opened_label.text == format_last_opened(stamp)


def test_repaint_last_opened_rewrites_table_rows():
    from datetime import datetime

    view = CloneListView()
    stamp = datetime.now().astimezone().replace(hour=5, minute=30).isoformat()
    record = CloneRecord(
        clone_name="TG2",
        source_app="Telegram",
        source_path="/Applications/Telegram.app",
        bundle_id="ru.keepcoder.Telegram",
        strategy="hard_clone",
        dest_path="/Apps/TG2.app",
        data_dir="/Data/TG2",
        created_at="2026-08-19T00:00:00Z",
        last_opened_at=stamp,
    )
    view._raw_clones = [record]
    view._records_by_name = {record.clone_name: record}
    view._apply_filter()
    assert "5:30" in view.table.data[0].last_opened

    later = datetime.now().astimezone().replace(hour=9, minute=15).isoformat()
    record.last_opened_at = later
    view.repaint_last_opened()

    assert "9:15" in view.table.data[0].last_opened


def test_update_clone_refreshes_each_clone_right_after_its_rebuild():
    async def _test():
        view = CloneListView()
        records = _versioned_records()
        view._raw_clones = records
        view._records_by_name = {record.clone_name: record for record in records}
        view.clone_service.update_clone = AsyncMock()
        view.refresh_clones = AsyncMock()
        refreshed: list[str] = []
        view._refresh_clone_status = AsyncMock(
            side_effect=lambda record: refreshed.append(record.clone_name)
        )

        await view.on_update_clone(records)

        assert refreshed == ["Alpha", "Beta"]
        assert view.clone_service.update_clone.await_count == 2

    asyncio.run(_test())


def test_clone_list_refuses_disabled_launch_and_update(toga_app):
    view = CloneListView()
    view.app_instance = MagicMock()
    view.app_instance.main_window.info_dialog = AsyncMock()
    record = CloneRecord(
        clone_name="App1",
        source_app="A1",
        source_path="/p1",
        bundle_id="b1",
        strategy="hard_clone",
        dest_path="/d1.app",
        data_dir="/data1",
        created_at="2026-08-20T10:00:00",
        disabled=True,
    )

    with patch("subprocess.Popen") as popen:
        asyncio.run(view.on_launch_clone(record))
    popen.assert_not_called()
    view.app_instance.main_window.info_dialog.assert_awaited_once()

    with patch.object(view.clone_service, "update_clone", new_callable=AsyncMock) as update:
        asyncio.run(view.on_update_clone(record))
    update.assert_not_awaited()

    with patch(
        "twinspace.gui.views.clone_list.CloneEditWindow"
    ) as edit_window:
        asyncio.run(view.on_edit_clone(record))
    edit_window.assert_not_called()
