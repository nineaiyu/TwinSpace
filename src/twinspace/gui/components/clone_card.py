"""CloneCard widget for presenting application clone instances."""

from pathlib import Path
from typing import Callable, Optional

import toga
from toga.style import Pack
from toga.style.pack import CENTER, COLUMN, HIDDEN, ROW, VISIBLE

from twinspace.core.i18n import t
from twinspace.core.state import CloneRecord
from twinspace.core.timestamps import format_last_opened
from twinspace.gui import cocoa_events
from twinspace.gui.cocoa_events import MenuEntry
from twinspace.gui.patch_cocoa import configure_cocoa_danger_button
from twinspace.gui.theme import Theme
from twinspace.validation import redact_url_credentials


class CloneCard(toga.Box):
    """Card widget rendering single clone instance metadata and action controls."""

    def __init__(
        self,
        record: CloneRecord,
        on_launch: Optional[Callable[[CloneRecord], None]] = None,
        on_open_dir: Optional[Callable[[CloneRecord], None]] = None,
        on_open_data_dir: Optional[Callable[[CloneRecord], None]] = None,
        on_update: Optional[Callable[[CloneRecord], None]] = None,
        on_edit: Optional[Callable[[CloneRecord], None]] = None,
        on_detail: Optional[Callable[[CloneRecord], None]] = None,
        on_delete: Optional[Callable[[CloneRecord], None]] = None,
        current_version: str = "",
        latest_version: str = "",
        update_available: bool = False,
        downgrade_available: bool = False,
    ):
        super().__init__(style=Pack(direction=COLUMN, margin=(6, 8, 8, 8), flex=1, background_color=Theme.BG_CARD))
        self.record = record
        self.selected = False
        self.running = False
        self.disabled = bool(getattr(record, "disabled", False))
        self._operation_text = ""
        self.update_available = bool(update_available)
        self.downgrade_available = bool(downgrade_available) and not update_available
        self.current_version = current_version
        self.latest_version = latest_version

        # Card Header: Icon + Name + Strategy Tag
        header = toga.Box(style=Pack(direction=ROW, align_items=CENTER, margin=(12, 14, 6, 14)))
        app_icon = cocoa_events.load_app_icon(record.dest_path, size=32)
        self._icon_view = None
        if app_icon is not None:
            self._icon_view = toga.ImageView(
                app_icon, style=Pack(width=32, height=32, margin_right=10)
            )
            header.add(self._icon_view)
            if self.disabled:
                cocoa_events.set_widget_opacity(self._icon_view, 0.4)
        self.label_name = toga.Label(
            record.clone_name,
            style=Pack(
                font_weight="bold",
                font_size=16,
                flex=1,
                color=Theme.TEXT_TERTIARY if self.disabled else Theme.TEXT_PRIMARY,
            ),
        )
        is_soft = record.strategy == "soft_clone"
        strat_badge = t("card_strategy_soft") if is_soft else t("card_strategy_hard")
        strat_color = Theme.BTN_SUCCESS if is_soft else Theme.ACCENT_BLUE
        self.label_strategy = toga.Label(
            strat_badge,
            style=Pack(font_size=12, font_weight="bold", color=strat_color),
        )
        self.label_env = None
        header.add(self.label_name)
        self.label_running = toga.Label(
            "",
            style=Pack(
                font_size=11.5,
                font_weight="bold",
                color=Theme.BTN_SUCCESS,
                margin_right=8,
            ),
        )
        header.add(self.label_running)
        self.label_disabled = toga.Label(
            t("app_tile_disabled") if self.disabled else "",
            style=Pack(
                font_size=11.5,
                font_weight="bold",
                color=Theme.TEXT_SECONDARY,
                margin_right=8,
            ),
        )
        header.add(self.label_disabled)
        if getattr(record, "env_group", ""):
            self.label_env = toga.Label(
                t("card_env_badge", name=record.env_group),
                style=Pack(
                    font_size=11,
                    font_weight="bold",
                    color=Theme.BADGE_CUSTOM_TEXT,
                    margin_right=8,
                ),
            )
            header.add(self.label_env)
        header.add(self.label_strategy)
        if self.update_available:
            update_badge_text = t("card_update_badge")
            update_badge_color = Theme.BTN_WARNING
        elif self.downgrade_available:
            update_badge_text = t("card_downgrade_badge")
            update_badge_color = Theme.BADGE_HARD_TEXT
        else:
            update_badge_text = ""
            update_badge_color = Theme.BTN_WARNING
        self.label_update = toga.Label(
            update_badge_text,
            style=Pack(
                font_size=11.5,
                font_weight="bold",
                color=update_badge_color,
                margin_left=8,
            ),
        )
        header.add(self.label_update)
        # Exposed so the list view can turn the header into a selection surface.
        self.header = header
        self.add(header)

        # Card Body: Metadata info
        body = toga.Box(style=Pack(direction=COLUMN, margin=(0, 14, 10, 14)))
        body.add(toga.Label(t("card_label_source", source_app=record.source_app), style=Pack(font_size=12.5, color=Theme.TEXT_MUTED, margin_bottom=3)))
        body.add(toga.Label(t("card_label_path", path=Path(record.dest_path).name), style=Pack(font_size=12, color=Theme.TEXT_TERTIARY, margin_bottom=3)))
        proxy_info = redact_url_credentials(record.proxy_summary) if record.proxy_enabled else t("card_proxy_disabled")
        body.add(toga.Label(t("card_label_proxy", proxy_info=proxy_info), style=Pack(font_size=12, color=Theme.TEXT_TERTIARY)))
        self.last_opened_label = toga.Label(
            format_last_opened(getattr(record, "last_opened_at", "")),
            style=Pack(font_size=11.5, color=Theme.TEXT_TERTIARY, margin_top=3),
        )
        body.add(self.last_opened_label)
        # The "old → new" line stays mounted and is hidden when there is
        # nothing to report, so refreshing one clone after a rebuild toggles
        # visibility instead of rebuilding the card.
        self.version_label = toga.Label(
            "",
            style=Pack(
                font_size=11.5,
                color=Theme.BTN_WARNING,
                margin_top=3,
                visibility=(
                    VISIBLE
                    if (self.update_available or self.downgrade_available)
                    else HIDDEN
                ),
            ),
        )
        body.add(self.version_label)
        self._paint_version_line()
        notes_raw = (getattr(record, "notes", "") or "").replace("\n", " ").replace("\r", "")
        if notes_raw:
            notes_display = (notes_raw[:40] + "…") if len(notes_raw) > 40 else notes_raw
            body.add(toga.Label(
                f"{t('win_edit_notes_label')} {notes_display}",
                style=Pack(font_size=11.5, color=Theme.TEXT_TERTIARY, margin_top=3),
            ))
        self.add(body)

        # Card Footer: Action buttons — use flex layout to prevent overflow on any card width
        actions = toga.Box(style=Pack(direction=ROW, align_items=CENTER, margin=(0, 10, 12, 10)))

        # 1-Click Direct Launch Button (flex=2: takes proportionally more space)
        # Callbacks read ``self.record`` at press time so a card can be reused
        # across renders while always acting on the record it currently shows.
        btn_launch = toga.Button(
            t("btn_launch"),
            on_press=lambda w: on_launch(self.record) if on_launch else None,
            enabled=not self.disabled,
            style=Pack(font_weight="bold", font_size=12, height=30, margin_right=4, flex=2),
        )
        btn_open_dir = toga.Button(t("btn_open_dir_short"), on_press=lambda w: on_open_dir(self.record) if on_open_dir else None, style=Pack(margin_right=4, height=30, font_size=11, flex=1))
        btn_update = toga.Button(t("btn_update_short"), on_press=lambda w: on_update(self.record) if on_update else None, enabled=not self.disabled, style=Pack(margin_right=4, height=30, font_size=11, flex=1))
        btn_edit = toga.Button(t("btn_edit_short"), on_press=lambda w: on_edit(self.record) if on_edit else None, enabled=not self.disabled, style=Pack(margin_right=4, height=30, font_size=11, flex=1))
        btn_detail = toga.Button(t("btn_detail_short"), on_press=lambda w: on_detail(self.record) if on_detail else None, style=Pack(height=30, font_size=11, flex=1))
        btn_delete = toga.Button(t("btn_delete_short"), on_press=lambda w: on_delete(self.record) if on_delete else None, style=Pack(height=30, font_size=11))
        configure_cocoa_danger_button(btn_delete)

        self.btn_launch = btn_launch
        self.btn_open_dir = btn_open_dir
        self.btn_update = btn_update
        self.btn_edit = btn_edit
        self.btn_detail = btn_detail
        self.btn_delete = btn_delete

        actions.add(btn_launch)
        actions.add(btn_open_dir)
        actions.add(btn_update)
        actions.add(btn_edit)
        actions.add(btn_detail)
        actions.add(toga.Box(style=Pack(flex=1)))
        actions.add(btn_delete)
        self.add(actions)

        # Action table for the context menu; buttons keep their own closures.
        self._actions = {
            "launch": on_launch,
            "open_dir": on_open_dir,
            "open_data_dir": on_open_data_dir,
            "update": on_update,
            "edit": on_edit,
            "detail": on_detail,
            "delete": on_delete,
        }
        # Pointer feedback, double-click launch and the right-click menu across
        # the whole card surface (no click handling here — selection recognizers
        # live on the header). The tooltip carries the full bundle path, which
        # the card itself only shows truncated to its basename.
        cocoa_events.attach_tile_interactions(
            self,
            on_double_click=self._handle_double_click,
            on_hover=self._handle_hover,
            menu_entries=self._menu_entries(),
            menu_handler=self._on_menu_action,
            tooltip=str(record.dest_path or record.clone_name),
            accessibility_label=record.clone_name,
        )

    def _menu_entries(self) -> tuple[MenuEntry, ...]:
        disabled = bool(getattr(self, "disabled", False))
        return (
            MenuEntry("launch", t("btn_launch"), enabled=not disabled),
            MenuEntry("open_dir", t("btn_open_dir_short")),
            MenuEntry("open_data_dir", t("btn_open_data_dir_short")),
            MenuEntry(
                "update", t("btn_update_short"), enabled=not disabled, separator=True
            ),
            MenuEntry("edit", t("btn_edit_short"), enabled=not disabled),
            MenuEntry("detail", t("btn_detail_short")),
            MenuEntry(
                "delete",
                t("btn_delete_short"),
                enabled=not self.running,
                separator=True,
            ),
        )

    def _on_menu_action(self, key: str) -> None:
        """Dispatch one right-click menu entry against the displayed record."""
        if getattr(self, "disabled", False) and key in ("launch", "update", "edit"):
            return
        callback = self._actions.get(key)
        if callback is not None:
            callback(self.record)

    def _paint_version_line(self) -> None:
        """Show or hide the version line without touching the widget tree."""
        wanted = self.update_available or self.downgrade_available
        text = ""
        if wanted:
            text = t(
                "card_version_line"
                if self.update_available
                else "card_downgrade_version_line",
                current=self.current_version or "-",
                latest=self.latest_version or "-",
            )
        if self.version_label.text != text:
            self.version_label.text = text
        self.version_label.style.color = (
            Theme.BTN_WARNING if self.update_available else Theme.BADGE_HARD_TEXT
        )
        visibility = VISIBLE if wanted else HIDDEN
        if self.version_label.style.visibility != visibility:
            self.version_label.style.visibility = visibility

    def set_update_info(
        self,
        update_available: bool,
        current_version: str = "",
        latest_version: str = "",
        downgrade_available: bool = False,
    ) -> None:
        """Repaint the "new version" badge in place (no widget rebuild)."""
        available = bool(update_available)
        downgraded = bool(downgrade_available) and not available
        current_version = current_version or self.current_version
        latest_version = latest_version or self.latest_version
        if (available, downgraded) == (
            self.update_available,
            self.downgrade_available,
        ) and (current_version, latest_version) == (
            self.current_version,
            self.latest_version,
        ):
            return
        self.update_available = available
        self.downgrade_available = downgraded
        self.current_version = current_version
        self.latest_version = latest_version
        if available:
            badge_text, badge_color = t("card_update_badge"), Theme.BTN_WARNING
        elif downgraded:
            badge_text, badge_color = t("card_downgrade_badge"), Theme.BADGE_HARD_TEXT
        else:
            badge_text, badge_color = "", Theme.BTN_WARNING
        if self.label_update.text != badge_text:
            self.label_update.text = badge_text
        self.label_update.style.color = badge_color
        self._paint_version_line()

    def set_running(self, running: bool) -> None:
        """Repaint the running dot in place (no widget rebuild)."""
        running = bool(running)
        if running == self.running:
            return
        self.running = running
        if not self._operation_text:
            self.label_running.text = ("● " + t("environment_running")) if running else ""
        # The context menu greys out "delete" while the clone runs.
        cocoa_events.update_tile_menu(self, self._menu_entries(), self._on_menu_action)

    def set_operation(self, text: str) -> None:
        """Show a transient operation caption ("↻ 删除中…") in the header.

        The running label doubles as the operation row: a busy clone is idle by
        definition, and the running marker comes back when the caption clears.
        """
        text = str(text or "")
        if text == self._operation_text:
            return
        self._operation_text = text
        if text:
            self.label_running.text = text
            self.label_running.style.color = Theme.BTN_WARNING
        else:
            self.label_running.text = ("● " + t("environment_running")) if self.running else ""
            self.label_running.style.color = Theme.BTN_SUCCESS

    def _handle_double_click(self) -> None:
        """Finder-style double-click opens the clone.

        ``open`` activates a running clone and launches an idle one, so the
        action is always valid — this is the fastest way to switch to a clone.
        """
        if getattr(self, "disabled", False):
            return
        callback = self._actions.get("launch")
        if callback is not None:
            callback(self.record)

    def _paint_surface(self, color: str) -> None:
        """Repaint the card surface with an explicit color.

        Always paint, never clear: wiping the layer would also wipe the card's
        own background, so every state names its color explicitly.
        """
        cocoa_events.set_hover_background(self, True, color, radius=14.0)

    def _handle_hover(self, active: bool) -> None:
        if self.selected:
            # Keep the selection surface visible while the pointer moves across it.
            return
        self._paint_surface(Theme.BG_HOVER if active else Theme.BG_CARD)

    def set_last_opened(self, value: str) -> None:
        """Repaint the last-opened line in place (no widget rebuild)."""
        self.record.last_opened_at = value
        self.last_opened_label.text = format_last_opened(value)

    def set_selected(self, selected: bool) -> None:
        """Tint the card surface while it takes part in a multi-selection."""
        selected = bool(selected)
        if selected == self.selected:
            return
        self.selected = selected
        self._paint_surface(Theme.BG_SELECTION if selected else Theme.BG_CARD)



