# ADR-0005 · Context authority in the desktop launcher

Accepted for the Windows launcher pilot on 2026-11-30.

The owner and portfolio reviewers need an optional desktop launcher that can also fit into a studio pipeline. The studio has authority over any project, shot, or task it supplies through the documented launch environment. Domino displays those values as read-only and preserves missing fields. When opened independently, Domino can use a user-selected local catalog. Demo mode supplies its own fixture context and runs against a fresh local workspace.

An editable override would make it possible to launch a DCC with a different identity from the one selected upstream. Locking incoming context also lets current and future studio launchers share the same interface without depending on one studio system. The receiver contract remains a separate input. See the [launcher specification](../specifications/dcc-launcher.md).
