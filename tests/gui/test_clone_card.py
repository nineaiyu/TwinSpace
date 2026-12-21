from datetime import datetime
from unittest.mock import MagicMock

from toga.style.pack import HIDDEN, VISIBLE

from twinspace.core.i18n import t
from twinspace.core.state import CloneRecord
from twinspace.gui.components.clone_card import CloneCard


def test_clone_card_render_and_actions():
    record = CloneRecord(
        clone_name="WeChat2",
        source_app="WeChat",
        source_path="/Applications/WeChat.app",
        bundle_id="com.tencent.xinWeChat",
        strategy="soft_clone",
        dest_path="/Users/test/TwinSpace/Apps/WeChat2.app",
        data_dir="/Users/test/TwinSpace/data/WeChat2",
        created_at="2026-08-20T10:00:00Z",
    )

    on_launch = MagicMock()
    on_open_dir = MagicMock()
    on_update = MagicMock()
    on_edit = MagicMock()
    on_detail = MagicMock()
    on_delete = MagicMock()

    card = CloneCard(
        record=record,
        on_launch=on_launch,
        on_open_dir=on_open_dir,
        on_update=on_update,
        on_edit=on_edit,
        on_detail=on_detail,
        on_delete=on_delete,
    )

    assert "WeChat2" in card.label_name.text
    assert "Soft" in card.label_strategy.text or "软包装" in card.label_strategy.text or "克隆" in card.label_strategy.text


def test_clone_card_shows_and_updates_last_opened():
    record = CloneRecord(
        clone_name="WeChat2",
        source_app="WeChat",
        source_path="/Applications/WeChat.app",
        bundle_id="com.tencent.xinWeChat",
        strategy="soft_clone",
        dest_path="/Users/test/TwinSpace/Apps/WeChat2.app",
        data_dir="/Users/test/TwinSpace/data/WeChat2",
        created_at="2026-08-20T10:00:00Z",
    )
    card = CloneCard(record=record)
    assert card.last_opened_label.text == ""

    stamp = datetime.now().astimezone().replace(hour=5, minute=30).isoformat()
    card.set_last_opened(stamp)

    assert card.record.last_opened_at == stamp
    assert "5:30" in card.last_opened_label.text


def _record() -> CloneRecord:
    return CloneRecord(
        clone_name="WeChat2",
        source_app="WeChat",
        source_path="/Applications/WeChat.app",
        bundle_id="com.tencent.xinWeChat",
        strategy="hard_clone",
        dest_path="/Users/test/TwinSpace/Apps/WeChat2.app",
        data_dir="/Users/test/TwinSpace/data/WeChat2",
        created_at="2026-08-20T10:00:00Z",
    )


def test_clone_card_hides_the_version_line_when_up_to_date():
    card = CloneCard(record=_record())

    assert card.update_available is False
    assert card.label_update.text == ""
    assert card.version_label.text == ""
    assert card.version_label.style.visibility == HIDDEN


def test_clone_card_set_update_info_repaints_in_place():
    card = CloneCard(
        record=_record(),
        current_version="1.0",
        latest_version="2.0",
        update_available=True,
    )

    assert card.label_update.text == t("card_update_badge")
    assert card.version_label.text == t(
        "card_version_line", current="1.0", latest="2.0"
    )
    assert card.version_label.style.visibility == VISIBLE

    card.set_update_info(False, "2.0", "2.0", False)

    assert card.update_available is False
    assert card.current_version == "2.0"
    assert card.label_update.text == ""
    assert card.version_label.text == ""
    assert card.version_label.style.visibility == HIDDEN


def test_clone_card_shows_disabled_state_and_blocks_actions():
    record = _record()
    record.disabled = True
    launch_calls: list[str] = []
    update_calls: list[str] = []
    card = CloneCard(
        record=record,
        on_launch=lambda r: launch_calls.append(r.clone_name),
        on_update=lambda r: update_calls.append(r.clone_name),
    )

    assert card.label_disabled.text == t("app_tile_disabled")
    assert card.btn_launch.enabled is False
    assert card.btn_update.enabled is False
    assert card.btn_edit.enabled is False

    entries = {entry.key: entry for entry in card._menu_entries()}
    assert entries["launch"].enabled is False
    assert entries["update"].enabled is False
    assert entries["edit"].enabled is False
    assert entries["delete"].enabled is True

    card._handle_double_click()
    card._on_menu_action("launch")
    card._on_menu_action("update")
    assert launch_calls == []
    assert update_calls == []

