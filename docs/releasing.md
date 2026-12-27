# Reproduce MacBench 1.4.2

Use a clean checkout with Python 3.9 or later. The build and replay use the standard library. Run these commands from the repository root.

```sh
python3 -B -m unittest discover -s tests -v
python3 -B tools/build_release.py --check
python3 -B tools/build_release.py
```

The check builds in temporary storage. The final command writes these files under `dist/` and refuses to replace different files. On a Mac, compare the results against the [recorded digests](1.4.2.sha256).

```sh
(cd dist && shasum -a 256 -c 1.4.2.sha256)
```

| File | Intended use |
| --- | --- |
| `macbench-1.4.2-py3-none-any.whl` | Interactive launcher, recorded controls and reports |
| `macbench_operator-1.4.2-py3-none-any.whl` | Reader plus operator components for a separately provisioned Mac |
| `MacBench-Cascade-study.zip` | Article, aggregate inputs and standalone replay |
| `1.4.2.sha256` | Expected digests for the three files above |

The 1.4.2 Research Edition preserves the [1.4.1.post1 artefacts](1.4.1.post1.sha256) and original measurements. The CLI reports the distribution version 1.4.2. The study protocol remains 1.4.1 so existing campaign identifiers and frozen records remain valid. Build the separate research assets following the [publication guide](publication.md).

The 1.4.1.post1 wheels added MIT metadata and the licence notice. The original [1.4.1 checksums](1.4.1.sha256) remain archived. The 1.4.1 wheels added study plans, context estimates and dataset tools alongside the frozen 1.2.0 benchmark core. The Cascade study ZIP is unchanged. To reproduce the earlier wheels, use a separate checkout of the `v1.2.0` tag and its [original digests](1.2.0.sha256). Live campaign authority stays with the separately provisioned Mac lab.

## Install the reader

```sh
python3 -m venv .venv
.venv/bin/python -m pip install --no-index --no-deps dist/macbench-1.4.2-py3-none-any.whl
.venv/bin/macbench --version
.venv/bin/macbench claude glimmer . --offline
.venv/bin/macbench doctor --target reader
```

Expect version `1.4.2`. The reader can report ready and still display a live hold. Install the operator only in its own environment. Both distributions use the same import and command names. [Local sessions](sessions.md) explains client and server setup.

## Before publishing a revision

- Review the tracked files, commit authors, study text, fixture permissions and intended licence. Keep private lab evidence out of the Git history.
- Run the tests and build from a fresh clone. Compare the release checksums with a trusted copy. A checksum in the same download is only a consistency check.
- If a package changes, use a new version and review the new evidence before changing the pins. Keep the original study archive immutable.
- Review the destination and visibility before creating a remote or pushing. The included CI workflow only checks the checkout and has no publication step.

## GitHub About and topics

Preview the [description and topics](../.github/about.json) offline with `python3 tools/github_about.py`. Once the named public repository exists and is connected as `origin`, use an authenticated GitHub CLI session to apply them.

```sh
python3 tools/github_about.py --apply
```

The command checks the destination and visibility, preserves existing topics and reads back the changes. It cannot create a repository, change its visibility or push commits or tags. If the repository moves, update the URLs in [pyproject.toml](../pyproject.toml) and [CITATION.cff](../CITATION.cff) alongside the About file.

[Back to overview](../README.md)


## Repair study review build

The [repair study](../studies/repair/README.md) has a separate, local draft archive. Run `python3 -IB tools/build_repair_study.py` from the checkout. The builder uses an explicit study file list plus the tracked controller modules, extracts to a fresh folder, checks the data replay and tests both the portable lab and controller. It prints a digest and writes to the ignored .local/research directory. It does not upload or tag anything.

For a later snapshot, wait for verified cleanup. Use `python3 -IB tools/collect_lite.py .local/new-snapshot` with a fresh destination. Inspect rows and private logs, reconcile human grades, update the snapshot assumptions in replay.py and refresh the paper before rebuilding. Do not silently change a published snapshot. The collector targets ABC repeats 1 and 3 only. Keep older results, exploratory work, and portable challenger runs in separate datasets.

## Lite paper and code bundle

Use `python3 -IB tools/build_suite.py` to package the [Lite paper, code and results](../studies/suite/README.md). The extracted bundle runs published.py against the fixed baseline, extension rows, rubric totals, combined CSV and dashboard. Verify SHA256SUMS at the archive root. Keep the private application out of the release and review the [licence boundaries](RIGHTS.md). Keep the four-profile schedule and reconstructed historical subsets separate from the publication observations.
