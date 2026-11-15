# Domino UPD repository instructions

- Start with [STATUS](docs/STATUS.md). For work on M01, use its [requirements](milestones/M01-delivery-conformance/REQUIREMENTS.md), [test plan](milestones/M01-delivery-conformance/TEST_PLAN.md), and [delivery specification](docs/specifications/delivery-conformance-0.2.md).
- Use `uv` for Python environment setup, dependency installation, and execution. Write Python command instructions with `uv venv`, `uv pip`, and `uv run` as appropriate.
- Before a new project or major feature, confirm goals, users, first deliverable, success criteria, constraints, and exclusions with the owner. Record the outcomes in the charter or milestone plan. Ask about consequential ambiguities and record significant decisions in [decisions](docs/decisions/). Use and disclose reversible defaults for routine choices.
- Before using a required plugin, name it and explain why. Check availability. Ask and wait if the plugin or required capability is unavailable or uncertain.
- Run prototype checks only against synthetic local data. The owner handles Kitsu and AYON verification manually. Never run scripts or tests against those systems, or create, edit, or delete production data.
- Delegate bounded work when a less expensive capable agent offers a net saving. Own integration and review. Avoid rereading files already read in the current session or restating code in replies.
- Update the specification alongside behavior changes. Record command, environment, and observed outcomes in the milestone progress log. Use STATUS to distinguish planned, implemented, verified, and accepted work.
- Open a PR only when asked.
