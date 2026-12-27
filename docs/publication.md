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
python3 -IB tools/research.py
```

The six publication PNGs are fixed 2,000-pixel-wide exports. To regenerate scalable versions of the charts from the verified rows, run `python3 -IB studies/suite/figures.py --out .local/figures`. The generator uses the Python standard library and embeds the local logo. Review the SVG files in a browser. For new raster exports, use an SVG renderer at the intrinsic 2,000-pixel width. Check text fit and data labels before replacing the PNGs. Font metrics and antialiasing may vary. Generated SVG files do not overwrite the published PNGs.

## Publication outputs

The builder writes to `.local/research/`. The full paper lives in [PAPER.md](../studies/suite/PAPER.md) and the dashboard source in [status.html](../studies/suite/status.html). Generated reading copies use relative links. Keep their assets together.

| File | Use |
|---|---|
| index.html or results.html | Interactive comparison and retrospective time limits |
| paper.html | Paper with section navigation, tables and all six figures |
| substack/index.html | Essay reading copy with four selected illustrations |
| MacBench-Lite-Site.zip | Extract into an empty folder. Its root is a static website suitable for GitHub Pages. |
| MacBench-Lite-Figures.zip | Six SVGs, six PNGs, source data, attribution and figure guide |
| MacBench-Lite-Substack.zip | Article Markdown, HTML, figures and rights notices |

Each ZIP includes SHA256SUMS. Run `shasum -a 256 -c SHA256SUMS` in the extracted folder. The site archive is an explicit selection. Never deploy the whole local working directory. The separate suite ZIP contains the verification code and historical appendix.

## Reading the figures

The task matrix distinguishes a blocked task from a started attempt. The spider charts use the three submitted reviews in extension.csv. Compare a given spoke across clients. Each starts at zero and uses the same labelled scale across all three charts. Larger values measure workload. Cache reuse is weighted by input tokens across the session. The areas and percentages have no grading role. The repair chart compares accepted attempts with the fastest observed time. The summary keeps review grades and elapsed seconds on separate scales.

The [publication dashboard](../studies/suite/status.html) uses local files and CSS filters. Open it in a browser with the figures directory beside it. Live boards omit the fixed publication plots. The template is dashboard.html.in. After editing it, run the following from the repository root to rebuild the HTML from the existing results, then verify the rows against the original receipts.

```sh
(cd studies/suite && python3 -B -c 'import csv,lite,pathlib; rows=list(csv.reader(pathlib.Path("results.csv").read_text().splitlines()))[1:]; pathlib.Path("status.html").write_text(lite.render(rows,True,publication=True))')
python3 -IB studies/suite/published.py
```

## Before sharing

1. Check [licence scope](RIGHTS.md), permissions for original task excerpts, author credit and repository visibility. Keep private review cards and the Film Atlas checkout out of Git. Review branch history and all new paths before pushing.
2. Check the [release instructions](releasing.md). Confirm the exact Git commit, data hashes and links from an unauthenticated session after the repository is available. The essay currently points to main. Replace the article links with the verified release tag before posting.
3. Open the preview in .local/research/substack. Copy the rendered article, upload the four original PNGs at the indicated positions and preserve their descriptions. Check the mobile and email previews, links, figures and captions. The local preview does not publish anything.
4. Archive the released snapshot and cite its precise version. Keep later replications separate and disclose changes in the changelog.
