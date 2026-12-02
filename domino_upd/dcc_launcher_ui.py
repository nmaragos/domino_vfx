"""Optional Windows desktop launcher for Domino UPD DCC integrations."""

from __future__ import annotations

import argparse
import json
import os
import queue
import threading
import tkinter as tk
import webbrowser
from pathlib import Path
from tempfile import NamedTemporaryFile
from tkinter import filedialog, messagebox, ttk

from .dcc_launcher import (
    HOSTS,
    LaunchContext,
    Launcher,
    Session,
    discover_executable,
    inherited_context,
    read_catalog,
)


def _preferences_path() -> Path:
    local_appdata = os.environ.get("LOCALAPPDATA")
    root = Path(local_appdata) if local_appdata else Path.home() / ".config"
    return root / "DominoUPD" / "launcher.json"


def _read_preferences(path: Path) -> tuple[dict, str]:
    try:
        preferences = json.loads(path.read_text(encoding="utf-8"))
        if not isinstance(preferences, dict):
            raise ValueError("Expected a JSON object")
        return preferences, ""
    except FileNotFoundError:
        return {}, ""
    except (OSError, ValueError) as error:
        return {}, f"Could not read launcher preferences. {error}"


def _write_preferences(path: Path, preferences: dict) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    temporary = None
    try:
        with NamedTemporaryFile(
            mode="w", encoding="utf-8", dir=path.parent, delete=False
        ) as stream:
            temporary = Path(stream.name)
            json.dump(preferences, stream, indent=2, ensure_ascii=False)
            stream.write("\n")
        temporary.replace(path)
    finally:
        if temporary is not None:
            temporary.unlink(missing_ok=True)


def _text(data: dict, key: str) -> str:
    value = data.get(key)
    return value if isinstance(value, str) else ""


class LauncherWindow:
    def __init__(self, root: tk.Tk, *, demo: bool, host: str | None):
        self.root = root
        self.launcher = Launcher()
        self.preferences_path = _preferences_path()
        preferences, preference_error = _read_preferences(self.preferences_path)

        self.incoming_workspace = os.environ.get("DOMINO_UPD_WORKSPACE", "").strip()
        self.incoming_context = inherited_context()

        self.mode = tk.StringVar(value="Demo" if demo else "Studio")
        self.host = tk.StringVar(value=host or next(iter(HOSTS)))
        self.executables = {}
        self.arguments = {}
        for key in HOSTS:
            executable = _text(preferences, f"{key}_executable")
            if not executable:
                discovered = discover_executable(key)
                executable = str(discovered) if discovered else ""
            self.executables[key] = executable
            self.arguments[key] = _text(preferences, f"{key}_arguments")
        self.configured_workspace = tk.StringVar(value=_text(preferences, "workspace"))
        self.workspace = tk.StringVar(value=self.incoming_workspace or self.configured_workspace.get())
        self.catalog_path = tk.StringVar(value=_text(preferences, "catalog"))
        self.executable = tk.StringVar()
        self.project = tk.StringVar()
        self.shot = tk.StringVar()
        self.task = tk.StringVar()
        self.context_status = tk.StringVar()
        self.status = tk.StringVar(value=preference_error or "Ready to launch.")
        self.hint = tk.StringVar()
        self.catalog: tuple[LaunchContext, ...] = ()
        self.catalog_error = ""
        self.loaded_catalog = ""
        self.displayed_host = None
        self.sessions: list[Session] = []
        self.results: queue.Queue[Session | Exception] = queue.Queue()
        self.busy = False

        self._build()
        self._show_host()
        self._refresh_catalog()
        self._show_mode()
        root.protocol("WM_DELETE_WINDOW", self._close)

    def _build(self) -> None:
        self.root.title("Domino UPD Launcher")
        self.root.geometry("790x680")
        self.root.minsize(660, 630)
        self.root.configure(background="#102431")
        style = ttk.Style(self.root)
        style.theme_use("clam")
        style.configure(".", font=("Segoe UI", 10), foreground="#20333e")
        style.configure("TFrame", background="#f5f8fa")
        style.configure("TLabel", background="#f5f8fa")
        style.configure("TLabelframe", background="#f5f8fa", bordercolor="#b5c6ce")
        style.configure("TLabelframe.Label", background="#f5f8fa", font=("Segoe UI", 10, "bold"))
        style.configure("TRadiobutton", background="#f5f8fa", padding=(4, 3))
        style.map("TRadiobutton", background=[("active", "#e4eef1")])
        style.configure("TButton", padding=(10, 5), background="#e4edf1", bordercolor="#a4bac4")
        style.map("TButton", background=[("active", "#d4e5eb"), ("disabled", "#edf2f4")])
        style.configure("Launch.TButton", padding=(18, 8), font=("Segoe UI", 10, "bold"))
        style.map(
            "Launch.TButton",
            background=[("disabled", "#d3dfe4"), ("active", "#135c51"), ("!disabled", "#176d60")],
            foreground=[("disabled", "#50636d"), ("!disabled", "#ffffff")],
        )

        header = tk.Frame(self.root, background="#102431", padx=26, pady=19)
        header.pack(fill="x")
        tk.Label(
            header, text="DOMINO UPD", font=("Segoe UI Semibold", 12),
            foreground="#83DFCB", background="#102431",
        ).pack(anchor="w")
        tk.Label(
            header, text="Delivery check launcher", font=("Segoe UI Semibold", 23),
            foreground="#FFFFFF", background="#102431",
        ).pack(anchor="w")

        body = ttk.Frame(self.root, padding=(24, 16, 24, 20))
        body.pack(fill="both", expand=True)
        body.columnconfigure(0, weight=1)
        choices = ttk.Frame(body)
        choices.grid(sticky="ew", pady=(0, 14))
        ttk.Label(choices, text="Mode").pack(side="left", padx=(0, 8))
        for mode in ("Studio", "Demo"):
            ttk.Radiobutton(
                choices, text=mode, variable=self.mode, value=mode, command=self._show_mode
            ).pack(side="left", padx=(0, 13))
        for key, label in reversed(tuple(HOSTS.items())):
            ttk.Radiobutton(
                choices, text=label, variable=self.host, value=key, command=self._show_host
            ).pack(side="right", padx=(10, 0))
        ttk.Label(choices, text="Application").pack(side="right", padx=(12, 0))

        executable = ttk.Frame(body)
        executable.grid(sticky="ew", pady=(0, 12))
        executable.columnconfigure(1, weight=1)
        ttk.Label(executable, text="Executable").grid(row=0, column=0, padx=(0, 10))
        ttk.Entry(executable, textvariable=self.executable).grid(row=0, column=1, sticky="ew")
        ttk.Button(executable, text="Browse…", command=self._browse_executable).grid(
            row=0, column=2, padx=(8, 0)
        )

        self.studio = ttk.LabelFrame(body, text="Studio settings", padding=12)
        self.studio.grid(sticky="ew", pady=(0, 12))
        self.studio.columnconfigure(1, weight=1)
        self.studio.columnconfigure(2, weight=1)
        self.studio.columnconfigure(3, weight=1)
        ttk.Label(self.studio, text="Workspace").grid(row=0, column=0, sticky="w")
        self.workspace_entry = ttk.Entry(self.studio, textvariable=self.workspace)
        self.workspace_entry.grid(row=0, column=1, columnspan=3, sticky="ew", padx=8)
        self.workspace_button = ttk.Button(self.studio, text="Browse…", command=self._browse_workspace)
        self.workspace_button.grid(row=0, column=4, columnspan=2, sticky="ew")

        ttk.Label(self.studio, text="Context catalog").grid(row=1, column=0, sticky="w", pady=8)
        self.catalog_entry = ttk.Entry(self.studio, textvariable=self.catalog_path)
        self.catalog_entry.grid(row=1, column=1, columnspan=3, sticky="ew", padx=8)
        self.catalog_entry.bind("<Return>", lambda _: self._refresh_catalog())
        self.catalog_browse = ttk.Button(self.studio, text="Browse…", command=self._browse_catalog)
        self.catalog_browse.grid(row=1, column=4)
        self.catalog_refresh = ttk.Button(self.studio, text="Refresh", command=self._refresh_catalog)
        self.catalog_refresh.grid(row=1, column=5, padx=(6, 0))

        self.context_boxes = []
        for column, (label, selection) in enumerate(
            (("Project", self.project), ("Shot", self.shot), ("Task", self.task)), start=1
        ):
            ttk.Label(self.studio, text=label).grid(row=2, column=column, sticky="w", padx=8)
            box = ttk.Combobox(self.studio, textvariable=selection, state="readonly", width=12)
            box.grid(row=3, column=column, sticky="ew", padx=8)
            box.bind("<<ComboboxSelected>>", lambda _, selected=column: self._select_context(selected))
            self.context_boxes.append(box)
        ttk.Label(self.studio, textvariable=self.context_status, wraplength=545).grid(
            row=4, column=0, columnspan=6, sticky="w", pady=(8, 10),
        )
        ttk.Label(self.studio, text="Startup arguments (one per line)").grid(
            row=5, column=0, columnspan=4, sticky="w"
        )
        self.argument_input = tk.Text(
            self.studio, height=3, relief="solid", borderwidth=1,
            font=("Consolas", 10), padx=5, pady=4, undo=True,
        )
        self.argument_input.grid(row=6, column=0, columnspan=6, sticky="ew", pady=(4, 0))

        ttk.Label(body, textvariable=self.hint, wraplength=575, justify="left").grid(
            sticky="w", pady=(0, 12)
        )
        actions = ttk.Frame(body)
        actions.grid(sticky="ew", pady=(2, 8))
        self.launch_button = ttk.Button(
            actions, text="Launch", style="Launch.TButton", command=self._launch
        )
        self.launch_button.pack(side="left")
        self.browser_button = ttk.Button(
            actions, text="Open evidence browser", command=self._open_evidence, state="disabled"
        )
        self.browser_button.pack(side="left", padx=(12, 6))
        self.folder_button = ttk.Button(
            actions, text="Open workspace", command=self._open_workspace, state="disabled"
        )
        self.folder_button.pack(side="left")
        ttk.Label(body, textvariable=self.status, wraplength=575, justify="left").grid(sticky="w")

    def _remember_host_fields(self) -> None:
        self.executables[self.displayed_host] = self.executable.get().strip()
        self.arguments[self.displayed_host] = self.argument_input.get("1.0", "end-1c")

    def _show_host(self) -> None:
        if self.displayed_host is not None:
            self._remember_host_fields()
        self.displayed_host = self.host.get()
        self.executable.set(self.executables[self.displayed_host])
        self.argument_input.delete("1.0", "end")
        self.argument_input.insert("1.0", self.arguments[self.displayed_host])
        self.argument_input.edit_reset()
        self._update_hint()

    def _show_mode(self) -> None:
        if self.mode.get() == "Demo":
            self.studio.grid_remove()
        else:
            self.studio.grid()
        self._update_hint()

    def _update_hint(self) -> None:
        label = f"Launch {HOSTS[self.host.get()]}"
        self.launch_button.configure(text=f"{label} Demo" if self.mode.get() == "Demo" else label)
        if self.mode.get() == "Studio":
            self.hint.set("Keep this window open while using the local evidence browser.")
        elif self.host.get() == "nuke":
            self.hint.set(
                "In Nuke, choose Domino UPD → Load synthetic demo. "
                "Open the demo Write node to run the delivery check."
            )
        else:
            self.hint.set(
                "In Houdini, add the Domino UPD shelf if needed. Open Check delivery and "
                "choose original.usda or corrected.usda from the demo workspace."
            )

    def _browse_executable(self) -> None:
        selected = filedialog.askopenfilename(
            parent=self.root, title=f"Choose {HOSTS[self.host.get()]} executable",
            filetypes=[("Windows executables", "*.exe"), ("All files", "*.*")],
        )
        if selected:
            self.executable.set(selected)

    def _browse_workspace(self) -> None:
        selected = filedialog.askdirectory(parent=self.root, title="Choose a studio workspace")
        if selected:
            self.workspace.set(selected)

    def _browse_catalog(self) -> None:
        selected = filedialog.askopenfilename(
            parent=self.root, title="Choose a context catalog",
            filetypes=[("Context catalog", "*.csv"), ("All files", "*.*")],
        )
        if selected:
            self.catalog_path.set(selected)
            self._refresh_catalog()

    def _refresh_catalog(self) -> None:
        if self.incoming_workspace:
            self.workspace_entry.configure(state="readonly")
            self.workspace_button.configure(state="disabled")
        locked = self.incoming_context is not None
        for control in (self.catalog_entry, self.catalog_browse, self.catalog_refresh):
            control.configure(state="disabled" if locked else "normal")
        if self.incoming_context:
            self.project.set(self.incoming_context.project)
            self.shot.set(self.incoming_context.shot)
            self.task.set(self.incoming_context.task)
            self.context_status.set("The calling pipeline controls this context.")
        else:
            self.loaded_catalog = self.catalog_path.get().strip()
            self.catalog = ()
            self.catalog_error = ""
            if self.loaded_catalog:
                try:
                    self.catalog = read_catalog(Path(self.loaded_catalog))
                except (OSError, ValueError) as error:
                    self.catalog_error = str(error)
                if not self.catalog and not self.catalog_error:
                    self.catalog_error = "Catalog has no project, shot, and task entries."
            self.context_status.set(
                self.catalog_error
                or ("Select a project, shot, and task." if self.catalog else "A context catalog is optional.")
            )
            self._select_context(0)
        if locked:
            for box in self.context_boxes:
                box.configure(state="disabled")

    def _select_context(self, changed: int) -> None:
        if changed < 1:
            self._set_options(0, self.project, {row.project for row in self.catalog})
        if changed < 2:
            self._set_options(
                1, self.shot, {row.shot for row in self.catalog if row.project == self.project.get()}
            )
        if changed < 3:
            self._set_options(
                2, self.task, {
                    row.task for row in self.catalog
                    if row.project == self.project.get() and row.shot == self.shot.get()
                },
            )

    def _set_options(self, index: int, selection: tk.StringVar, values: set[str]) -> None:
        options = sorted(values, key=lambda value: (value.casefold(), value))
        self.context_boxes[index].configure(values=options, state="readonly" if options else "disabled")
        if selection.get() not in values:
            selection.set(options[0] if len(options) == 1 else "")

    def _save(self) -> str:
        self._remember_host_fields()
        if not self.incoming_workspace:
            self.configured_workspace.set(self.workspace.get())
        preferences = {
            "workspace": self.configured_workspace.get(),
            "catalog": self.catalog_path.get().strip(),
        }
        for key in HOSTS:
            preferences[f"{key}_executable"] = self.executables[key]
            preferences[f"{key}_arguments"] = self.arguments[key]
        try:
            _write_preferences(self.preferences_path, preferences)
        except OSError as error:
            return f" Could not save launcher preferences. {error}"
        return ""

    def _launch(self) -> None:
        if self.busy:
            return
        demo = self.mode.get() == "Demo"
        host = self.host.get()
        executable_text = self.executable.get().strip()
        if not executable_text:
            self.status.set(f"Browse to the {HOSTS[host]} executable.")
            return
        context = None
        workspace = None
        arguments = ()
        if not demo:
            if self.incoming_context:
                context = self.incoming_context
            else:
                if self.catalog_path.get().strip() != self.loaded_catalog:
                    self._refresh_catalog()
                if self.catalog_error:
                    self.status.set("Choose a readable catalog and refresh it, or clear the catalog path.")
                    return
                if self.catalog:
                    if not all((self.project.get(), self.shot.get(), self.task.get())):
                        self.status.set("Select a project, shot, and task before launching.")
                        return
                    context = LaunchContext(self.project.get(), self.shot.get(), self.task.get())
            workspace_text = self.workspace.get().strip()
            workspace = Path(workspace_text) if workspace_text else None
            arguments = tuple(
                line for line in self.argument_input.get("1.0", "end-1c").splitlines()
                if line.strip()
            )

        warning = self._save()
        self.status.set(f"Starting {HOSTS[host]}…")
        self.busy = True
        self.launch_button.configure(state="disabled")

        def launch() -> None:
            try:
                result = self.launcher.launch(
                    host, Path(executable_text), demo=demo, workspace=workspace,
                    context=context, arguments=arguments,
                )
            except Exception as error:
                self.results.put(error)
            else:
                self.results.put(result)

        threading.Thread(target=launch, daemon=True).start()
        self.root.after(100, self._finish_launch, host, warning)

    def _finish_launch(self, host: str, warning: str) -> None:
        try:
            result = self.results.get_nowait()
        except queue.Empty:
            self.root.after(100, self._finish_launch, host, warning)
            return
        self.busy = False
        self.launch_button.configure(state="normal")
        if isinstance(result, Exception):
            self.status.set(f"Could not start {HOSTS[host]}. {result}{warning}")
            return
        self.sessions.append(result)
        self.browser_button.configure(state="normal" if result.url else "disabled")
        self.folder_button.configure(state="normal")
        self.status.set(
            f"Started {HOSTS[host]}. Workspace: {result.workspace}\n"
            f"Keep the launcher open while using the local service.{warning}"
        )
        self.root.after(1500, self._check_startup, result, warning)

    def _check_startup(self, session: Session, warning: str) -> None:
        code = session.process.poll()
        if code and self.sessions[-1] is session and not self.busy:
            self.status.set(
                f"{HOSTS[session.host]} exited during startup (code {code}). "
                f"Check the executable, license, and DCC startup output.{warning}"
            )

    def _open_evidence(self) -> None:
        try:
            if not webbrowser.open(self.sessions[-1].url):
                self.status.set(f"Open this address in your browser: {self.sessions[-1].url}")
        except (OSError, webbrowser.Error) as error:
            self.status.set(f"Could not open the evidence browser. {error}")

    def _open_workspace(self) -> None:
        try:
            os.startfile(str(self.sessions[-1].workspace))
        except (OSError, AttributeError) as error:
            self.status.set(f"Could not open the workspace. {error}")

    def _close(self) -> None:
        if self.busy:
            messagebox.showinfo(
                "Launch in progress", "Wait for the current launch to finish before closing.",
                parent=self.root,
            )
            return
        if self.sessions and not messagebox.askokcancel(
            "Close Domino UPD Launcher",
            "Closing stops the local services started by this launcher. "
            "DCC applications stay open. Close the launcher?",
            parent=self.root,
        ):
            return
        warning = self._save()
        if warning:
            messagebox.showwarning("Launcher preferences", warning.strip(), parent=self.root)
        self.launcher.close()
        self.root.destroy()


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--demo", action="store_true", help="Open with Demo selected.")
    parser.add_argument("--dcc", choices=tuple(HOSTS), help="Select the initial DCC.")
    args = parser.parse_args(argv)
    try:
        root = tk.Tk()
    except tk.TclError as error:
        parser.exit(2, f"Could not open the desktop launcher. {error}\n")
    incoming = inherited_context() or os.environ.get("DOMINO_UPD_WORKSPACE")
    LauncherWindow(root, demo=args.demo or not incoming, host=args.dcc)
    root.mainloop()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
