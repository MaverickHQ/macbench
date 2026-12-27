# Publishing MacBench Lite

The [GitHub study](../studies/suite/README.md) contains the measured data, methods and technical paper. The [Substack edition](../studies/suite/SUBSTACK.md) assembles the three [source reports](../studies/README.md) with a personal introduction, configuration notes and conclusion.

## Editorial workflow

Edit the three files under studies/suite/reports and the framing text in compose.py. Keep the technical paper in sync. Then run these commands from the repository root.

```sh
python3 -IB studies/suite/compose.py
python3 -IB studies/suite/compose.py --check
python3 -IB studies/suite/published.py
python3 -B studies/suite/test_lite.py
python3 -IB tools/build_suite.py
python3 -IB tools/substack.py
```

The four publication PNGs are fixed 2,000-pixel-wide exports. To regenerate scalable versions of the charts from the verified rows, run `python3 -IB studies/suite/figures.py --out .local/figures`. The generator uses the Python standard library and embeds the local logo. Review the SVG files in a browser. For new raster exports, use an SVG renderer at the intrinsic 2,000-pixel width. Check text fit and data labels before replacing the PNGs. Font metrics and antialiasing may vary. Generated SVG files do not overwrite the published PNGs.

## Before sharing

1. Check [licence scope](../RIGHTS.md), permissions for original task excerpts, author credit and repository visibility. Keep private review cards and the Film Atlas checkout out of Git. Review branch history and all new paths before pushing.
2. Check the [release instructions](releasing.md). Confirm the exact Git commit, data hashes and links from an unauthenticated session after the repository is available. The article targets the configured GitHub repository and the v1.4.1.post1 paper snapshot.
3. Open the preview in .local/research/substack. Copy the rendered article, upload the four original PNGs at the indicated positions and preserve their descriptions. Check the mobile and email previews, links, figures and captions. The local preview does not publish anything.
4. Archive the released snapshot and cite its precise version. Keep later replications separate and disclose changes in the changelog.
