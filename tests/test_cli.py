"""Tests for TwinSpace CLI entrypoint."""

from unittest.mock import patch

from click.testing import CliRunner

from twinspace.cli.main import cli


def test_cli_help():
    runner = CliRunner()
    result = runner.invoke(cli, ["--help"])
    assert result.exit_code == 0
    assert "TwinSpace - macOS application cloning engine." in result.output
    assert "clone" in result.output
    assert "doctor" in result.output
    assert "list" in result.output
    assert "probe" in result.output
    assert "recipe" in result.output
    assert "remove" in result.output
    assert "update" in result.output
    assert "version" in result.output
    assert "wizard" in result.output


def test_cli_subcommands_english_help():
    runner = CliRunner(env={"COLUMNS": "160"})

    # clone
    res = runner.invoke(cli, ["clone", "--help"])
    assert res.exit_code == 0
    assert "Clone a macOS application." in res.output
    assert "Clone application name." in res.output
    assert "Display name shown in Dock/Finder" in res.output
    assert "Path to custom icon file" in res.output
    assert "--language" in res.output
    assert "Target output directory" in res.output
    assert "Custom data storage directory" in res.output

    # doctor
    res = runner.invoke(cli, ["doctor", "--help"])
    assert res.exit_code == 0
    assert "Check environment prerequisites" in res.output

    # list
    res = runner.invoke(cli, ["list", "--help"])
    assert res.exit_code == 0
    assert "List all cloned applications." in res.output

    # probe
    res = runner.invoke(cli, ["probe", "--help"])
    assert res.exit_code == 0
    assert "Probe application architecture, entitlements, and recommended recipe." in res.output
    assert "Save recipe to local recipe repository" in res.output
    assert "Save generated recipe YAML to specified file path." in res.output
    assert "Output probe results in JSON format." in res.output

    # recipe
    res = runner.invoke(cli, ["recipe", "--help"])
    assert res.exit_code == 0
    assert "Manage and inspect application clone recipes." in res.output

    # recipe list
    res = runner.invoke(cli, ["recipe", "list", "--help"])
    assert res.exit_code == 0
    assert "List all built-in and custom recipes." in res.output

    # recipe show
    res = runner.invoke(cli, ["recipe", "show", "--help"])
    assert res.exit_code == 0
    assert "Show recipe details for a specific bundle ID." in res.output

    # remove
    res = runner.invoke(cli, ["remove", "--help"])
    assert res.exit_code == 0
    assert "Remove a cloned application." in res.output
    assert "--with-data" in res.output
    assert "--keep-data" in res.output

    # update
    res = runner.invoke(cli, ["update", "--help"])
    assert res.exit_code == 0
    assert "Update a cloned application." in res.output

    # version
    res = runner.invoke(cli, ["version", "--help"])
    assert res.exit_code == 0
    assert "Display TwinSpace version and environment information." in res.output

    # wizard
    res = runner.invoke(cli, ["wizard", "--help"])
    assert res.exit_code == 0
    assert "Interactive cloning wizard." in res.output


def test_cli_open_refuses_disabled_clone():
    from twinspace.core.state import CloneRecord

    record = CloneRecord(
        clone_name="App1",
        source_app="App",
        source_path="/Applications/App.app",
        bundle_id="com.example.app",
        strategy="hard_clone",
        dest_path="/Applications/App1.app",
        data_dir="/tmp/App1",
        created_at="2026-08-20T00:00:00Z",
        disabled=True,
    )
    with patch("twinspace.cli.cmd_open.StateManager.load", return_value=[record]):
        result = CliRunner().invoke(cli, ["open", "App1"])
    assert result.exit_code == 1
    assert "disabled" in result.output.lower()


