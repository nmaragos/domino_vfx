# M05 plan · Generate delivery requirements

The owner approved generating requirements in the local browser app. The first operator should be able to reuse show rules across shots and review a generated contract without editing JSON.

1. Create and select a saved show profile in the existing workspace.
2. Enter shot and frame range, select the delivery folder, and preview the checks.
3. Generate a 0.2 contract, validate with the existing engine, and retain that contract with the result.
4. Verify two different shots and frame ranges with the same profile. Reopen and download both contracts from saved runs.

Use the existing Windows workstation, `uv`, and synthetic EXR deliveries. The first workflow uses operator-entered shot details. Production-system adapters, shared profile management, and DCC panels are later work.

See the [specification](../../docs/specifications/show-profile-requirements.md) for the profile fields and generation rules and [progress](PROGRESS.md) for the observed results.
