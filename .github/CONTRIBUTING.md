# Contributing to MacBench

Start with the [two controls](../README.md#offline-demo) and [architecture overview](../docs/architecture.md). Use Python 3.9 or later. No model or access to the original Mac is required for the portable tests.

## Local checks

```sh
python3 -B -m unittest discover -s tests -v
python3 -B tools/build_release.py --check
```

For a focused run, use a pattern such as `python3 -B -m unittest discover -s tests -p 'test_scoring.py'`. The release check also compares exact bytes with the recorded 1.4.1.post1 digests. A change to a packaged file will break that comparison until reviewed as a new release.

The interactive command lives under `macbench/interactive/`. Use `./bin/macbench` to exercise the combined CLI from a checkout. Test launch arguments with synthetic settings and mock transports. Keep real credentials and inference out of CI.

## Propose a change

- Describe the behaviour you observed and the expected outcome. Include a small synthetic example.
- Add a regression test that fails before the fix. Exercise the CLI or a public component. For device behaviour, use a temporary home and a simulated host.
- Keep the command examples and exit codes current. Preserve the distinction between skipped, attempted and graded work.
- Follow [the study method](../docs/method.md) for new experiments. Give each published study its own directory, aggregate inputs, replay code, checksums and limits.
- Inspect the staged diff. Exclude machine paths, raw requests, private code, credentials and model files. See [security and privacy](SECURITY.md).

The original lab and its private release history are maintained separately. A clean checkout must remain sufficient for the offline examples.

## Context studies

Append observations and limitations to [the field notes](../studies/lite/context-notes.md). Keep raw evidence private. After changing sizing logic, run `python3 -B tools/context_guide.py` to refresh the offline calculator and `python3 -B tools/context_guide.py --check` to check it against the CLI estimator. Review the worked examples in [the context guide](../docs/context.md) before committing.

## Extend the published comparison

Read the [dataset card](../studies/suite/DATASET.md) and [licensing status](../docs/RIGHTS.md). Keep new measurements separate from the frozen snapshot. Document model revision, client, hardware, dates, sampling, fixture, task limits, starts, blocked cases and scoring provenance. Supply a minimal offline reproduction and a machine-readable table. Remove private inputs and logs. Run `python3 -B studies/suite/test_lite.py` and `python3 -IB tools/build_suite.py` for study changes.
