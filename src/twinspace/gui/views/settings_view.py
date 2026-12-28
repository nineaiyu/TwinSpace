"""Settings View for managing global application preferences and data directories."""

import platform
import subprocess
from pathlib import Path

import toga
from toga.style import Pack
from toga.style.pack import CENTER, COLUMN, ROW

from twinspace import __version__
from twinspace.core.config import (
    DEFAULT_APPS_DIR,
    DEFAULT_DATA_DIR,
    DEFAULT_TWINSPACE_DIR,
    get_config_value,
    set_config_value,
)
from twinspace.core.host_resources import (
    HOST_RESOURCE_GROUPS,
    RESOURCE_GROUP_ORDER,
    default_selections,
    normalize_selections,
)
from twinspace.core.i18n import (
    SUPPORTED_LANGUAGES_MAP,
    detect_system_language,
    get_configured_language,
    save_configured_language,
    set_language,
    t,
)
from twinspace.core.logger import get_logger
from twinspace.gui import cocoa_events
from twinspace.gui.components.form_card import FormCard
from twinspace.gui.components.top_bar import TopHeaderBar
from twinspace.gui.theme import Theme
from twinspace.gui.windows.release_notes import ReleaseNotesWindow
from twinspace.validation import (
    validate_host,
    validate_path_component,
    validate_proxy_credential,
    validate_proxy_port,
)

logger = get_logger("gui.settings")


class SettingsView(toga.Box):
    """Global preferences panel including Finder directory reveal, language preferences, and default configs."""

    def __init__(self, app: toga.App | None = None):
        super().__init__(style=Pack(direction=COLUMN, flex=1, background_color=Theme.BG_WINDOW))
        self.app_instance = app

        # Top Header Bar
        self.top_bar = TopHeaderBar(
            title=t("nav_settings"),
            action_label=t("settings_btn_save"),
            on_action=self.on_save_settings,
            action_symbol="checkmark.circle",
        )
        self.add(self.top_bar)

        # Scrollable container for settings cards
        scroll = toga.ScrollContainer(style=Pack(flex=1), horizontal=False)
        content_box = toga.Box(style=Pack(direction=COLUMN, margin=(0, 24, 20, 24)))
        scroll.content = content_box
        self.add(scroll)

        # ── Card 1: Language Preference ────────────────────────────────────── #
        card_lang = FormCard(t("settings_card_language"))

        lang_items = list(SUPPORTED_LANGUAGES_MAP.values())
        current_cfg = get_configured_language()
        current_item = SUPPORTED_LANGUAGES_MAP.get(current_cfg, lang_items[0])

        self.select_language = toga.Selection(
            items=lang_items,
            value=current_item,
            on_change=self._on_language_changed,
            style=Pack(flex=1, font_size=12.5),
        )
        card_lang.add_row(t("settings_label_language"), self.select_language, margin_bottom=0)
        card_lang.add_hint(t("settings_hint_language"), margin_top=6, margin_bottom=0)
        content_box.add(card_lang)

        # ── Card 2: Data & Storage Management ──────────────────────────────── #
        card_dir = FormCard(t("settings_card_storage"))

        # Root Workspace Directory input row
        current_base = get_config_value("base_dir", str(DEFAULT_TWINSPACE_DIR))
        self.input_base_dir = toga.TextInput(value=str(current_base), on_change=self._on_base_dir_changed, style=Pack(flex=1, margin_right=8, font_size=13.5))
        self.btn_browse_base = toga.Button(t("btn_browse_dir"), on_press=self._on_browse_base, style=Pack(height=30, font_size=13))
        cocoa_events.configure_button_icon(self.btn_browse_base, "folder")
        row_base = card_dir.add_row(t("settings_label_root"), self.input_base_dir, margin_bottom=0)
        row_base.add(self.btn_browse_base)

        card_dir.add_hint(t("settings_hint_paths"), margin_top=6, margin_bottom=0)
        card_dir.add_divider(margin_top=12, margin_bottom=10)

        # Dynamic subdirectories labels synchronized with root directory
        self.label_apps_dir = toga.Label(t("settings_label_apps_dir", path=str(DEFAULT_APPS_DIR)), style=Pack(font_size=12, color=Theme.TEXT_TERTIARY, margin_bottom=4))
        self.label_data_dir = toga.Label(t("settings_label_data_dir", path=str(DEFAULT_DATA_DIR)), style=Pack(font_size=12, color=Theme.TEXT_TERTIARY))
        card_dir.add(self.label_apps_dir, self.label_data_dir)

        self.btn_open_finder = toga.Button(
            t("settings_btn_open_finder"),
            on_press=self.on_open_data_dir_in_finder,
            style=Pack(font_weight="bold", font_size=13, height=30),
        )
        cocoa_events.configure_button_icon(self.btn_open_finder, "folder")
        self.btn_cleanup_caches = toga.Button(
            t("settings_btn_cleanup"),
            on_press=self.on_cleanup_caches,
            style=Pack(font_size=13, height=30, margin_left=8),
        )
        cocoa_events.configure_button_icon(self.btn_cleanup_caches, "trash")
        card_dir.add_action_row(
            self.btn_open_finder, self.btn_cleanup_caches, margin_top=12
        )
        card_dir.add_hint(t("settings_hint_cleanup"), margin_top=6, margin_bottom=0)
        content_box.add(card_dir)

        # ── Card 3: Default Proxy ──────────────────────────────────────────── #
        card_proxy = FormCard(t("settings_card_proxy"))

        cfg_proxy = get_config_value("default_proxy", {})
        default_proxy_enabled = bool(cfg_proxy.get("enabled", False))
        default_proxy_type = cfg_proxy.get("type", "http")
        default_proxy_host = cfg_proxy.get("host", "127.0.0.1")
        default_proxy_port = str(cfg_proxy.get("port", 7890))
        default_proxy_user = cfg_proxy.get("username", "")
        default_proxy_has_auth = bool(default_proxy_user)
        default_proxy_pass = ""
        if default_proxy_has_auth:
            try:
                from twinspace.core.keychain import get_default_proxy_password
                p = get_default_proxy_password()
                if p:
                    default_proxy_pass = p
            except Exception:
                pass

        self.switch_proxy = toga.Switch(
            t("settings_switch_proxy_default"),
            value=default_proxy_enabled,
            on_change=self._on_proxy_toggle,
            style=Pack(margin_bottom=10, font_size=13),
        )
        card_proxy.add(self.switch_proxy)

        row_proxy = toga.Box(style=Pack(direction=ROW, align_items=CENTER))
        self.select_proxy_type = toga.Selection(
            items=["http", "https", "socks5"],
            value=default_proxy_type if default_proxy_type in ["http", "https", "socks5"] else "http",
            style=Pack(width=105, margin_right=8, font_size=12.5),
        )
        self.input_proxy_host = toga.TextInput(value=default_proxy_host, style=Pack(flex=1, margin_right=8, font_size=13.5))
        self.input_proxy_port = toga.TextInput(value=default_proxy_port, style=Pack(width=90, font_size=13.5))
        row_proxy.add(self.select_proxy_type)
        row_proxy.add(self.input_proxy_host)
        row_proxy.add(self.input_proxy_port)
        card_proxy.add(row_proxy)

        # Proxy Auth Section — same 120pt label column as the rest of the card.
        card_proxy.add_divider(margin_top=14, margin_bottom=10)
        box_auth = toga.Box(style=Pack(direction=COLUMN))
        self.switch_proxy_auth = toga.Switch(
            t("proxy_auth_enable"),
            value=default_proxy_has_auth,
            on_change=self._on_auth_toggle,
            style=Pack(margin_bottom=10, font_size=13),
        )
        box_auth.add(self.switch_proxy_auth)

        self.input_proxy_user = toga.TextInput(
            value=default_proxy_user,
            placeholder=t("proxy_auth_username"),
            style=Pack(flex=1, font_size=13),
        )
        box_auth.add(
            card_proxy.make_row(
                t("proxy_auth_username"),
                self.input_proxy_user,
                margin_bottom=8,
            )
        )

        self.input_proxy_pass = toga.PasswordInput(
            value=default_proxy_pass,
            placeholder=t("proxy_auth_password"),
            style=Pack(flex=1, font_size=13),
        )
        box_auth.add(
            card_proxy.make_row(
                t("proxy_auth_password"),
                self.input_proxy_pass,
                margin_bottom=0,
            )
        )

        box_auth.add(
            toga.Label(
                t("proxy_auth_password_hint"),
                style=Pack(
                    font_size=11,
                    color=Theme.TEXT_MUTED,
                    margin_top=6,
                    margin_left=FormCard.label_width,
                ),
            )
        )
        card_proxy.add(box_auth)
        content_box.add(card_proxy)

        # ── Card 4: Window & Tray Preferences ──────────────────────────────── #
        card_tray = FormCard(t("settings_card_tray"))

        current_tray_cfg = bool(get_config_value("minimize_to_tray", False))
        self.switch_minimize_to_tray = toga.Switch(
            t("settings_switch_minimize_to_tray"),
            value=current_tray_cfg,
            on_change=self._on_minimize_to_tray_changed,
            style=Pack(margin_bottom=4, font_size=13),
        )
        card_tray.add(self.switch_minimize_to_tray)
        card_tray.add_hint(t("settings_hint_minimize_to_tray"), margin_top=2, margin_bottom=0)
        content_box.add(card_tray)

        # ── Card 4.5: Environment Launch ────────────────────────────────────── #
        card_launch = FormCard(t("settings_card_launch"))
        try:
            saved_interval = float(get_config_value("launch_interval", 2.0) or 2.0)
        except (TypeError, ValueError):
            saved_interval = 2.0
        self.input_launch_interval = toga.TextInput(
            value=str(saved_interval),
            style=Pack(width=90, height=28),
        )
        row_launch = toga.Box(style=Pack(direction=ROW, align_items=CENTER, margin_bottom=4))
        row_launch.add(toga.Label(t("settings_launch_interval"), style=Pack(font_size=13, margin_right=10)))
        row_launch.add(self.input_launch_interval)
        card_launch.add(row_launch)
        card_launch.add_hint(t("settings_hint_launch_interval"), margin_top=2, margin_bottom=0)
        content_box.add(card_launch)

        # ── Card 4.6: Backups ──────────────────────────────────────────────── #
        card_backup = FormCard(t("settings_card_backup"))
        self.switch_auto_backup = toga.Switch(
            t("settings_switch_auto_backup"),
            value=bool(get_config_value("auto_backup", False)),
            style=Pack(margin_bottom=4, font_size=13),
        )
        card_backup.add(self.switch_auto_backup)
        try:
            saved_retention = int(get_config_value("backup_retention", 5) or 5)
        except (TypeError, ValueError):
            saved_retention = 5
        self.input_backup_retention = toga.TextInput(
            value=str(saved_retention),
            style=Pack(width=90, height=28),
        )
        row_backup = toga.Box(style=Pack(direction=ROW, align_items=CENTER, margin_bottom=4))
        row_backup.add(
            toga.Label(
                t("settings_backup_retention"),
                style=Pack(font_size=13, margin_right=10),
            )
        )
        row_backup.add(self.input_backup_retention)
        card_backup.add(row_backup)
        card_backup.add_hint(t("settings_hint_backup"), margin_top=2, margin_bottom=0)
        content_box.add(card_backup)

        # ── Card 4.7: Host Resource Mapping ────────────────────────────────── #
        card_resources = FormCard(t("settings_card_host_resources"))
        # Before the user has ever saved this card, show the recommended
        # defaults pre-selected (master switch on). After a manual save the
        # stored selection is shown exactly as saved.
        resource_cfg = get_config_value("host_resources", None)
        if isinstance(resource_cfg, dict):
            configured_master = bool(resource_cfg.get("enabled", False))
            saved_selections = normalize_selections(resource_cfg.get("selections"))
        else:
            configured_master = True
            saved_selections = default_selections()
        self.switch_host_resources = toga.Switch(
            t("settings_switch_host_resources"),
            value=configured_master,
            on_change=self._on_host_resources_toggle,
            style=Pack(margin_bottom=4, font_size=13),
        )
        card_resources.add(self.switch_host_resources)
        # One switch per catalog resource; labels are generated from the catalog
        # (key + linked paths) so new catalog entries need no extra i18n keys.
        self.resource_switches: dict[str, dict[str, toga.Switch]] = {}
        for group in RESOURCE_GROUP_ORDER:
            group_header = toga.Label(
                t(f"resources_group_{group}"),
                style=Pack(font_size=12.5, font_weight="bold", color=Theme.TEXT_MUTED, margin_top=8, margin_bottom=2),
            )
            card_resources.add(group_header)
            self.resource_switches[group] = {}
            for key, paths in HOST_RESOURCE_GROUPS[group].items():
                resource_switch = toga.Switch(
                    f"{key}  ·  {', '.join(paths)}",
                    value=key in saved_selections.get(group, []),
                    style=Pack(margin_bottom=5, font_size=12.5),
                )
                self.resource_switches[group][key] = resource_switch
                card_resources.add(resource_switch)
        card_resources.add_hint(t("settings_hint_host_resources"), margin_top=6, margin_bottom=0)
        content_box.add(card_resources)

        # ── Card 5: System Info ────────────────────────────────────────────── #
        card_info = FormCard(t("settings_card_about"))
        for info_text in (
            t("settings_label_version", ver=__version__),
            t("settings_label_python", ver=platform.python_version(), arch=platform.machine()),
            t("settings_label_os", ver=platform.mac_ver()[0] or "macOS"),
        ):
            card_info.add(toga.Label(info_text, style=Pack(font_size=12.5, color=Theme.TEXT_MUTED, margin_bottom=5)))

        self.btn_release_notes = toga.Button(
            t("settings_btn_release_notes"),
            on_press=self.on_open_release_notes,
            style=Pack(height=30, font_size=13),
        )
        card_info.add_action_row(self.btn_release_notes, margin_top=10)
        content_box.add(card_info)

        self.release_notes_window: ReleaseNotesWindow | None = None
        self._on_proxy_toggle(self.switch_proxy)
        self._on_host_resources_toggle(self.switch_host_resources)

    def _on_host_resources_toggle(self, widget: toga.Switch) -> None:
        master_on = bool(widget.value)
        for group_switches in self.resource_switches.values():
            for resource_switch in group_switches.values():
                resource_switch.enabled = master_on

    def _on_proxy_toggle(self, widget: toga.Switch) -> None:
        enabled = bool(widget.value)
        self.select_proxy_type.enabled = enabled
        self.input_proxy_host.enabled = enabled
        self.input_proxy_port.enabled = enabled
        self.switch_proxy_auth.enabled = enabled
        auth_enabled = enabled and bool(self.switch_proxy_auth.value)
        self.input_proxy_user.enabled = auth_enabled
        self.input_proxy_pass.enabled = auth_enabled

    def _on_auth_toggle(self, widget: toga.Switch) -> None:
        auth_enabled = bool(self.switch_proxy.value) and bool(widget.value)
        self.input_proxy_user.enabled = auth_enabled
        self.input_proxy_pass.enabled = auth_enabled

    def on_open_release_notes(self, widget: toga.Button):
        """Open or focus the ReleaseNotesWindow."""
        self.release_notes_window = ReleaseNotesWindow()
        self.release_notes_window.show()

    def _on_language_changed(self, widget: toga.Selection):
        if widget.value is None:
            return
        selected_label = str(widget.value)
        selected_code = "auto"
        for code, label in SUPPORTED_LANGUAGES_MAP.items():
            if label == selected_label or selected_label.startswith(code + " ") or (code == "auto" and "auto" in selected_label.lower()):
                selected_code = code
                break

        save_configured_language(selected_code)
        if selected_code == "auto":
            detected = detect_system_language()
            set_language(detected)
        else:
            set_language(selected_code)

        if self.app_instance and hasattr(self.app_instance, "retranslate_ui"):
            self.app_instance.retranslate_ui()

    def _on_minimize_to_tray_changed(self, widget: toga.Switch) -> None:
        val = bool(widget.value)
        set_config_value("minimize_to_tray", val)
        logger.info(f"Minimize to tray preference changed to {val}")
        if self.app_instance and hasattr(self.app_instance, "tray_service") and self.app_instance.tray_service:
            if val:
                self.app_instance.tray_service.enable()
            else:
                self.app_instance.tray_service.disable()
                from twinspace.gui.app import set_macos_dock_visible
                set_macos_dock_visible(True)

    def _on_base_dir_changed(self, widget: toga.TextInput) -> None:
        self._sync_storage_labels()

    def _sync_storage_labels(self) -> None:
        raw = self.input_base_dir.value.strip() if hasattr(self, "input_base_dir") and self.input_base_dir.value else ""
        base_path = Path(raw) if raw else DEFAULT_TWINSPACE_DIR
        if hasattr(self, "label_apps_dir"):
            self.label_apps_dir.text = t("settings_label_apps_dir", path=str(base_path / "Apps"))
        if hasattr(self, "label_data_dir"):
            self.label_data_dir.text = t("settings_label_data_dir", path=str(base_path / "Data"))

    def on_open_data_dir_in_finder(self, widget: toga.Button):
        """Open default base directory in macOS Finder."""
        base_dir = Path(self.input_base_dir.value.strip() or str(DEFAULT_TWINSPACE_DIR))
        logger.info(f"Opening data directory in Finder: '{base_dir}'")
        try:
            base_dir.mkdir(parents=True, exist_ok=True)
        except (OSError, PermissionError):
            pass
        try:
            subprocess.Popen(["open", str(base_dir)])
        except Exception as e:
            logger.warning(f"Failed to open directory in Finder: {e}")

    def on_cleanup_caches(self, widget: toga.Button):
        """Open the storage cleanup window for every clone cache."""
        clone_service = getattr(self.app_instance, "clone_service", None)
        if clone_service is None:
            return
        from twinspace.gui.windows.cache_cleanup import CacheCleanupWindow

        CacheCleanupWindow(self.app_instance, clone_service).show()

    async def _on_browse_base(self, widget: toga.Button):
        if self.app_instance and hasattr(self.app_instance, "main_window"):
            try:
                selected = await self.app_instance.main_window.dialog(toga.SelectFolderDialog(
                    title=t("dialog_select_root_dir_title"),
                    initial_directory=Path(self.input_base_dir.value.strip() or str(DEFAULT_TWINSPACE_DIR)),
                ))
                if selected:
                    self.input_base_dir.value = str(selected)
                    self._sync_storage_labels()
            except Exception:
                pass

    async def on_save_settings(self, widget: toga.Button):
        base_dir = self.input_base_dir.value.strip()
        proxy_enabled = bool(self.switch_proxy.value)
        minimize_to_tray = self.switch_minimize_to_tray.value
        set_config_value("minimize_to_tray", bool(minimize_to_tray))

        if base_dir:
            try:
                validate_path_component(base_dir, field="base_dir")
            except ValueError as e:
                if self.app_instance and hasattr(self.app_instance, "main_window"):
                    await self.app_instance.main_window.dialog(toga.ErrorDialog(
                        t("dialog_validation_error_title"),
                        str(e),
                    ))
                return

        port = 7890
        host = self.input_proxy_host.value.strip() or "127.0.0.1"
        if proxy_enabled:
            try:
                validate_host(host)
                port_str = self.input_proxy_port.value.strip()
                try:
                    port = int(port_str)
                except ValueError:
                    raise ValueError(f"Invalid proxy port: {port_str!r}. Expected an integer 1-65535.")
                validate_proxy_port(port)

                if self.switch_proxy_auth.value:
                    user = self.input_proxy_user.value.strip()
                    pwd = self.input_proxy_pass.value or ""
                    validate_proxy_credential(user, field="username")
                    validate_proxy_credential(pwd, field="password")
            except ValueError as e:
                if self.app_instance and hasattr(self.app_instance, "main_window"):
                    await self.app_instance.main_window.dialog(toga.ErrorDialog(
                        t("dialog_validation_error_title"),
                        str(e),
                    ))
                return

        proxy_dict = {
            "enabled": proxy_enabled,
            "type": str(self.select_proxy_type.value),
            "host": host,
            "port": port,
        }

        if proxy_enabled and self.switch_proxy_auth.value:
            user = self.input_proxy_user.value.strip()
            pwd = self.input_proxy_pass.value or ""
            proxy_dict["username"] = user
            try:
                from twinspace.core.keychain import (
                    delete_default_proxy_password,
                    save_default_proxy_password,
                )
                if pwd:
                    save_default_proxy_password(pwd)
                else:
                    delete_default_proxy_password()
            except Exception:
                pass
        else:
            try:
                from twinspace.core.keychain import delete_default_proxy_password
                delete_default_proxy_password()
            except Exception:
                pass

        set_config_value("base_dir", base_dir or str(DEFAULT_TWINSPACE_DIR))
        set_config_value("default_proxy", proxy_dict)

        interval_str = self.input_launch_interval.value.strip() or "2"
        try:
            interval = float(interval_str)
        except ValueError:
            interval = -1.0
        if not 0 <= interval <= 30:
            if self.app_instance and hasattr(self.app_instance, "main_window"):
                await self.app_instance.main_window.dialog(toga.ErrorDialog(
                    t("dialog_validation_error_title"),
                    t("settings_err_launch_interval"),
                ))
            return
        set_config_value("launch_interval", interval)

        set_config_value("auto_backup", bool(self.switch_auto_backup.value))
        retention_str = self.input_backup_retention.value.strip() or "5"
        try:
            retention = int(retention_str)
        except ValueError:
            retention = 0
        if not 1 <= retention <= 50:
            if self.app_instance and hasattr(self.app_instance, "main_window"):
                await self.app_instance.main_window.dialog(toga.ErrorDialog(
                    t("dialog_validation_error_title"),
                    t("settings_err_backup_retention"),
                ))
            return
        set_config_value("backup_retention", retention)

        # Host resource mapping: persist config and regenerate the launcher list file.
        resources_enabled = bool(self.switch_host_resources.value)
        resource_selections = {
            group: [key for key, sw in self.resource_switches[group].items() if sw.value]
            for group in RESOURCE_GROUP_ORDER
        }
        resources_effective = resources_enabled and any(resource_selections.values())
        set_config_value(
            "host_resources",
            {"enabled": resources_effective, "selections": resource_selections},
        )
        try:
            from twinspace.core.host_resources import sync_resources_list
            sync_resources_list()
        except Exception as e:
            logger.warning(f"Failed to sync host resource list: {e}")

        enabled_resources = [k for keys in resource_selections.values() for k in keys] if resources_effective else []
        logger.info(f"Settings saved: base_dir='{base_dir}', proxy_enabled={proxy_enabled}, minimize_to_tray={minimize_to_tray}, host_resources={enabled_resources or 'off'}")
        if self.app_instance and hasattr(self.app_instance, "main_window"):
            await self.app_instance.main_window.dialog(toga.InfoDialog(
                t("dialog_settings_saved_title"),
                t("dialog_settings_saved_msg"),
            ))


