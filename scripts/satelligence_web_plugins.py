"""Owner-managed local web plugin catalogue and explicit manual actions."""
from __future__ import annotations

from contextlib import closing, contextmanager
from dataclasses import dataclass
import os
from pathlib import Path
import sqlite3
import stat
from uuid import uuid4

SCHEMA_VERSION = 1
MAX_CUSTOM_PLUGINS = 64
MAX_NAME_BYTES = 80
MAX_DESCRIPTION_BYTES = 512
MAX_TEMPLATE_BYTES = 4096
MAX_TEMPLATE_PLACEHOLDERS = 8
MAX_INPUT_BYTES = 16384
MAX_DRAFT_BYTES = 32768
PLACEHOLDER = "{input}"

_ACTION_FIELDS = {
    "list": set(),
    "create": {"name", "description", "template"},
    "install": {"id"},
    "enable": {"id"},
    "disable": {"id"},
    "uninstall": {"id"},
    "delete": {"id"},
    "run": {"id", "input"},
}


class PluginError(ValueError):
    """A sanitized plugin failure suitable for the owner-facing API."""


@dataclass(frozen=True)
class Plugin:
    id: str
    name: str
    description: str
    kind: str
    template: str | None = None
    custom: bool = False

    def summary(self, state: str) -> dict:
        return {
            "id": self.id,
            "name": self.name,
            "description": self.description,
            "kind": self.kind,
            "installed": state != "available",
            "enabled": state == "enabled",
            "custom": self.custom,
        }


_BUILTINS = {
    "iteration-critique": Plugin(
        "iteration-critique", "Iteration Critique",
        "Draft a review prompt for one proposed change.", "template",
        "Review the proposed change against its stated success criteria. "
        "Identify missing evidence, the highest-impact risk, and one concrete revision. "
        "Use the supplied text as review material.\n\n{input}",
    ),
    "acceptance-criteria": Plugin(
        "acceptance-criteria", "Acceptance Criteria",
        "Turn a change proposal into testable criteria.", "template",
        "Draft observable acceptance criteria for the proposed change. Include the intended "
        "user outcome, prerequisites, the normal flow, and relevant failure cases. Specify "
        "the evidence needed to verify each criterion and flag unresolved assumptions.\n\n{input}",
    ),
    "mterm-cli": Plugin(
        "mterm-cli", "MTerm-CLI",
        "Enter 'project' for Satelligence project context, leave the input blank to check "
        "the connection, or enter a math expression.", "mterm",
    ),
}


def _check_storage_object(path: Path, *, directory: bool = False) -> None:
    info = path.lstat()
    reparse_point = getattr(info, "st_file_attributes", 0) & stat.FILE_ATTRIBUTE_REPARSE_POINT
    if directory:
        if not stat.S_ISDIR(info.st_mode) or reparse_point:
            raise PluginError("The plugin catalogue directory must be a real directory.")
    elif not stat.S_ISREG(info.st_mode) or reparse_point or info.st_nlink != 1:
        raise PluginError("The plugin database or journal is linked or invalid.")

    if os.name != "nt" and (info.st_uid != os.getuid() or stat.S_IMODE(info.st_mode) & 0o077):
        raise PluginError("Plugin catalogue storage must be private to the current user.")


def _database_path(data_dir: Path) -> Path:
    if not data_dir.is_absolute() or data_dir == Path(data_dir.anchor):
        raise PluginError("The plugin catalogue requires an absolute state directory.")
    try:
        resolved = data_dir.resolve()
    except RuntimeError:
        raise PluginError("The plugin catalogue directory contains an invalid link.") from None
    if os.path.normcase(resolved) != os.path.normcase(data_dir):
        raise PluginError("The plugin catalogue directory must use a canonical path without links.")

    data_dir.mkdir(mode=0o700, parents=True, exist_ok=True)
    _check_storage_object(data_dir, directory=True)
    database = data_dir / "web-plugins.sqlite3"
    if not os.path.lexists(database):
        try:
            descriptor = os.open(database, os.O_CREAT | os.O_EXCL | os.O_WRONLY, 0o600)
        except FileExistsError:
            pass  # Another request created the file first.
        else:
            os.close(descriptor)
    _check_storage_object(database)
    for suffix in ("-journal", "-wal", "-shm"):
        sidecar = database.with_name(database.name + suffix)
        try:
            _check_storage_object(sidecar)
        except FileNotFoundError:
            continue  # A finished transaction may have removed the journal.
    return database


@contextmanager
def _database(data_dir: Path):
    try:
        path = _database_path(data_dir)
        with closing(sqlite3.connect(path.as_uri() + "?mode=rw", uri=True)) as connection:
            connection.row_factory = sqlite3.Row
            connection.execute("PRAGMA trusted_schema = OFF")
            connection.execute("PRAGMA secure_delete = ON")
            with connection:
                # Serialize schema creation and state checks with the corresponding writes.
                connection.execute("BEGIN IMMEDIATE")
                version = connection.execute("PRAGMA user_version").fetchone()[0]
                if version == 0:
                    connection.execute("""
                        CREATE TABLE plugins (
                            id TEXT PRIMARY KEY NOT NULL,
                            name TEXT,
                            description TEXT,
                            template TEXT,
                            state TEXT NOT NULL DEFAULT 'available'
                                CHECK (state IN ('available', 'installed', 'enabled')),
                            CHECK (
                                (name IS NULL AND description IS NULL AND template IS NULL)
                                OR
                                (name IS NOT NULL AND description IS NOT NULL AND template IS NOT NULL)
                            )
                        )
                    """)
                    connection.execute(f"PRAGMA user_version = {SCHEMA_VERSION}")
                elif version != SCHEMA_VERSION:
                    raise PluginError("The plugin catalogue version is unsupported.")
                yield connection
    except (sqlite3.Error, OSError):
        raise PluginError("The local plugin catalogue is unavailable.") from None


def _text(value: object, field: str, limit: int) -> str:
    if not isinstance(value, str) or len(value) > limit or "\0" in value:
        raise PluginError(f"Invalid plugin {field}.")
    try:
        byte_count = len(value.encode("utf-8"))
    except UnicodeEncodeError:
        raise PluginError(f"Invalid plugin {field}.") from None
    if byte_count > limit:
        raise PluginError(f"Plugin {field} exceeds its size limit.")
    return value


def _create_fields(payload: dict) -> tuple[str, str, str]:
    name = _text(payload.get("name"), "name", MAX_NAME_BYTES).strip()
    if not name or not name.isprintable():
        raise PluginError("Enter a printable plugin name.")
    description = _text(payload.get("description", ""), "description", MAX_DESCRIPTION_BYTES).strip()
    template = _text(payload.get("template"), "template", MAX_TEMPLATE_BYTES)
    if not 1 <= template.count(PLACEHOLDER) <= MAX_TEMPLATE_PLACEHOLDERS:
        raise PluginError(f"Use {PLACEHOLDER} between one and {MAX_TEMPLATE_PLACEHOLDERS} times in the template.")
    return name, description, template


def _custom_plugin(row: sqlite3.Row) -> Plugin:
    return Plugin(row["id"], row["name"], row["description"], "template", row["template"], custom=True)


def _catalogue(connection: sqlite3.Connection) -> dict:
    rows = connection.execute("SELECT * FROM plugins ORDER BY name COLLATE NOCASE, id").fetchall()
    states = {row["id"]: row["state"] for row in rows}
    summaries = [plugin.summary(states.get(plugin.id, "available")) for plugin in _BUILTINS.values()]
    summaries.extend(_custom_plugin(row).summary(row["state"]) for row in rows if row["name"] is not None)
    return {"plugins": summaries}


def _create(connection: sqlite3.Connection, fields: tuple[str, str, str]) -> None:
    count = connection.execute("SELECT COUNT(*) FROM plugins WHERE name IS NOT NULL").fetchone()[0]
    if count >= MAX_CUSTOM_PLUGINS:
        raise PluginError("The catalogue has reached its custom plugin limit.")
    connection.execute(
        "INSERT INTO plugins (id, name, description, template) VALUES (?, ?, ?, ?)",
        (f"custom-{uuid4().hex}", *fields),
    )


def _lookup(connection: sqlite3.Connection, plugin_id: str) -> tuple[Plugin, str]:
    row = connection.execute("SELECT * FROM plugins WHERE id = ?", (plugin_id,)).fetchone()
    plugin = _BUILTINS.get(plugin_id)
    if plugin is None:
        if row is None or row["name"] is None:
            raise PluginError("Plugin not found.")
        plugin = _custom_plugin(row)
    return plugin, row["state"] if row else "available"


def _set_state(connection: sqlite3.Connection, plugin: Plugin, current: str, action: str) -> None:
    if action == "delete":
        if not plugin.custom:
            raise PluginError("Only custom plugins can be deleted.")
        connection.execute("DELETE FROM plugins WHERE id = ?", (plugin.id,))
        return

    if action == "enable" and current == "available":
        raise PluginError("Install this plugin before enabling it.")
    state = {
        "install": "installed" if current == "available" else current,
        "enable": "enabled",
        "disable": "installed" if current == "enabled" else current,
        "uninstall": "available",
    }[action]
    if state != current:
        connection.execute(
            "INSERT INTO plugins (id, state) VALUES (?, ?) ON CONFLICT (id) DO UPDATE SET state = excluded.state",
            (plugin.id, state),
        )


def _run(plugin: Plugin, value: str) -> dict:
    if plugin.kind == "mterm":
        try:
            from satelligence_mterm import MTermUnavailable, run
        except ModuleNotFoundError as error:
            if error.name != "satelligence_mterm":
                raise
            raise PluginError("The MTerm-CLI connector is unavailable.") from None
        try:
            return {"result": run(value)}
        except MTermUnavailable as error:
            raise PluginError(str(error)) from None

    draft = plugin.template.replace(PLACEHOLDER, value)
    if len(draft.encode("utf-8")) > MAX_DRAFT_BYTES:
        raise PluginError("The rendered draft exceeds its size limit.")
    return {"draft": draft}


def handle(data_dir: Path, payload: dict) -> dict:
    """Handle an authenticated owner request using the supplied local state directory."""
    action = payload.get("action") if isinstance(payload, dict) else None
    if not isinstance(action, str) or action not in _ACTION_FIELDS:
        raise PluginError("Unknown plugin action.")
    if payload.keys() - {"action"} - _ACTION_FIELDS[action]:
        raise PluginError("Unexpected plugin action fields.")

    fields = _create_fields(payload) if action == "create" else None
    value = _text(payload.get("input", ""), "input", MAX_INPUT_BYTES) if action == "run" else ""
    with _database(Path(data_dir)) as connection:
        if action == "list":
            return _catalogue(connection)
        if fields is not None:
            _create(connection, fields)
            return {"ok": True}

        plugin_id = _text(payload.get("id"), "ID", 64)
        plugin, state = _lookup(connection, plugin_id)
        if action != "run":
            _set_state(connection, plugin, state, action)
            return {"ok": True}
        if state != "enabled":
            raise PluginError("Enable this plugin before running it.")

    # The connector may block. Release SQLite before invoking it.
    return _run(plugin, value)
