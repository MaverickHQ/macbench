# Security and privacy

The [offline demo](../README.md#offline-demo) uses recorded responses and local temporary data. No account, model credentials or cloud connection are needed.

## Interactive client sessions

- `--offline` previews the client, model and working directory. `--check` verifies the executable and requests the oMLX model list on loopback. Neither starts an agent.
- A [local session](../docs/sessions.md) hands the selected project to an installed CLI. Review the executable on PATH and the project before starting. The launcher supplies the local oMLX key in the child environment. Tools and subprocesses may inherit it. Use a dedicated local key and avoid displaying or sharing environment dumps.
- The client can change files and use tools. Review permission prompts and check client-specific settings, network access and session retention. The benchmark sandbox and operator cleanup do not cover interactive sessions.
- Preserve the local key and client state outside the repository. MacBench never needs model weights or credentials committed to Git.

## Python dependency coverage

The local build backend and both wheels have no external Python requirements. The figure generator also uses only the standard library. The root uv.lock records the resolved project. After any dependency change, regenerate the lock with uv, check it with `uv lock --check`, and rerun the scanner. Keep browser, Python interpreter, external model services and private lab prerequisites under separate review.

The checkpoint verifier in macbench/study/context.py accepts historical Git blob IDs for compatibility and uses SHA-256 for 64-character digests. New local pins use SHA-256. Treat a matching legacy ID as an inventory check only. Verify the origin of checkpoints separately.

## Reporting a concern

Use a private channel to the repository owner. Include the version, the command you ran, the expected behaviour and a minimal reproduction using synthetic data. If no private channel is available, ask the owner for one without posting sensitive details.

Keep credentials, authorisation receipts, raw prompts, client output, private submissions and personal paths out of issues, pull requests and logs. If you accidentally disclose a credential, revoke it with its issuer.

## Data boundaries

- Use `MACBENCH_HOME` or `--home` to isolate experiments. The journal can contain identifiers and local results. Treat it as private.
- Review the contents of a report before sharing it. An ignore rule does not remove data that Git already tracks.
- Verify an archive against a trusted digest before running its code. Keep the study replay separate from live device controls.
- A successful offline check grants no authority over a model, endpoint or user session. Leave interrupted cleanup to the owner of the original lab.

## Live studies

Run the operator only against a trusted, separately provisioned lab. Set `MACBENCH_HOME` to a private directory outside a synced or shared project. The study journal contains private code, raw model responses and tool arguments. The publication command writes selected fields locally. Review them before sharing. Leave the host lease intact if a check reports uncertain cleanup. See [operator prerequisites](../docs/studies.md).
