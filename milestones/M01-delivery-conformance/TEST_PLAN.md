# M01 test plan

Run from the repository root on Python 3.11 or newer. All inputs are synthetic and local.

```sh
python -m unittest discover -s tests -v
python -m domino_upd validate fixtures/contract.json fixtures/delivery
```

| Requirements | Method | Expected evidence |
| --- | --- | --- |
| R01 | Feed malformed JSON, unsupported versions, duplicate keys, wrong field types, and invalid paths or hashes. | Contract rejection. CLI exit 2, empty stdout, stderr diagnostic. |
| R02 | Copy the tracked delivery into temporary storage. Remove, mutate, or replace artifacts. Simulate an operating-system read error. | Missing, mismatch, wrong-type, or unreadable code, with observed digest only for a complete read. |
| R02 | Simulate symbolic-link and Windows reparse-point metadata without creating a privileged filesystem link. | Rejection before opening the artifact. |
| R03 | Exercise pass, fail, and review, including mixed outcomes and repeated reads. | Exit codes 0, 1, and 3. Evidence in contract order and failure taking precedence over review. Stable report on unchanged inputs. |
| R04 | Validate the repository fixture with the public CLI. | Expected pass, version, contract ID, path, and matching digest. |
| R05 | Planned. Generate a tiny EXR sequence and vary one input property per fixture. | Specific evidence for gaps, incorrect headers, color metadata, and missing dependencies. |
| R06 | Planned. Render representative pass, fail, and review reports to HTML. | Human-readable evidence and safe rendering of input text. |
| R07 | Planned. Run both approaches against the same fixtures and change a delivery rule in each. | Comparable results and a recorded account of changed files, test changes, and diagnostic differences. |

Use temporary directories for adverse filesystem scenarios. Compare report fields and status semantics directly. Record the command, interpreter, and observed results in [progress](PROGRESS.md).
