# M01 test plan

Run from the repository root after [setting up the uv environment](../../README.md#set-up-with-uv). All inputs are synthetic and local. Tests that open EXR files skip when the library is absent. The redirection example uses PowerShell 7.

```sh
uv pip install -r requirements-exr.txt
uv run python -m unittest discover -s tests -v
uv run python -m domino_upd validate fixtures/contract.json fixtures/delivery
uv run python -m domino_upd validate fixtures/exr/contract.json fixtures/exr/delivery > report.json
uv run python -m domino_upd render-html report.json report.html
uv run python tools/compare_delivery.py
```

| Requirements | Method | Expected evidence |
| --- | --- | --- |
| R01 | Feed malformed JSON, unsupported versions, duplicate keys, wrong field types, and invalid paths or hashes. | Contract rejection. CLI exit 2, empty stdout, stderr diagnostic. |
| R02 | Copy the tracked delivery into temporary storage. Remove, mutate, or replace artifacts. Simulate an operating-system read error. | Missing, mismatch, wrong-type, or unreadable code, with observed digest only for a complete read. |
| R02 | Simulate symbolic-link and Windows reparse-point metadata without creating a privileged filesystem link. | Rejection before opening the artifact. |
| R03 | Exercise pass, fail, and review, including mixed outcomes and repeated reads. | Exit codes 0, 1, and 3. Evidence in contract order and failure taking precedence over review. Stable report on unchanged inputs. |
| R04 | Validate the repository fixture with the public CLI. | Expected pass, version, contract ID, path, and matching digest. |
| R05 | Use the synthetic three-frame EXR delivery. Vary frame presence, width, channels, color tag, read validity, part count, and dependency digest. | Path-specific missing-frame evidence, header differences, review for unsupported or unreadable headers, and dependency checksum evidence. |
| R06 | Render saved reports from both versions. Exercise status rendering, malformed evidence, escaped input, and a full EXR run via the CLI. | Standalone HTML with evidence and safe rendering of text. |
| R07 | Run both approaches against the same delivery copies and extend the required frame range in each. | Matching statuses, exit codes, and per-path codes. Record the change surfaces and diagnostic differences. |

Use temporary directories for adverse filesystem scenarios. Compare report fields and status semantics directly. Record the command, interpreter, and observed results in [progress](PROGRESS.md).
