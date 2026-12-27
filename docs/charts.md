# Charts

A chart is a saved **description** (type, columns, filters, labels). Its numbers are never
stored: they are calculated from the dataset's file each time the chart is drawn, so a chart
cannot disagree with its data. The original file and cleaned versions are only read.

```
builder ─ config ─▶ API: rules ─▶ analytics engine ─▶ values ─▶ chart-option.ts ─▶ ECharts
                      app/charts      calculates             arranges, never computes
```

## Library: Apache ECharts

| | ECharts 6.1 | Plotly (`plotly.js-dist-min` 4.3) |
| --- | --- | --- |
| Needed chart types, including box and heatmap | built in | built in |
| Download | only what is used: about 230 KB gzipped, on chart pages only | several MB, one file |
| Rendering | canvas, with SVG for export | SVG and WebGL |
| Zoom, legend, tooltips | built in | built in |
| Licence | Apache-2.0 | MIT |

Plotly is stronger for 3D and very large scientific plots, which are not needed here. Tooltips
use ECharts' `richText` mode, so text from a file is drawn as text and never becomes HTML.

## Types and rules

| Type | Needs | Calculation |
| --- | --- | --- |
| bar, horizontal bar | any column; optional split | `series` |
| stacked | a split column; count or sum | `series` |
| line, area | dates or numbers along the bottom; a split area needs count or sum | `series` |
| pie, donut | count or sum, no negative values; at most 7 slices plus "Other" | `series` |
| scatter | two number columns; optional split (3 groups plus "Other") | `points` |
| histogram | a number column | `distribution` |
| box plot | a number column; optionally a box per category | `boxplot` |
| correlation heatmap | 2 to 12 number columns; Pearson or Spearman | `correlation` |

The builder offers only fitting columns. The API checks again (`app/charts/rules.py`) and
answers with a reason: `chart_needs_order`, `chart_needs_split`, `chart_not_additive`,
`chart_negative_values`, or an analysis error such as `analysis_wrong_type`. There are no
dual axes: two measures of different size belong in two charts.

Limits: 50 bar categories (20 by default), 1000 points along an ordered axis, 8 series,
2000 scatter points (thinned evenly, extremes kept, with a warning), 30 boxes. What is left
out is reported under the chart. Box whiskers reach the last value within 1.5 × IQR.

## Screens

- `/charts` — saved charts.
- `/datasets/{id}/charts/new` — the builder: the chart follows every change of a setting by itself, and
  is saved when it is right. It starts with the money of sales by the first text column; the money is chosen
  [as for a report](reading-files.md#which-column-is-the-money), not as the first column of numbers,
  which is often a price.
- `/charts/{id}` — reopen, change, save over or as a copy, delete.

Every chart has a table of the same numbers and downloads as PNG or SVG (made in the browser;
series hidden in the legend stay hidden in the file). Zoom is Ctrl + wheel, so scrolling the
page over a chart still scrolls the page; long category axes also get a slider.

Days, weeks and months are named in the reader's language, with their year where the chart has more than one;
the table has the year always.

Colours are a fixed order of eight, one set for the light and one for the dark look; they are never
cycled. `tests/contrast.test.ts` holds them to it: each stands out from its background, and neighbours
stay apart for people who do not tell red from green or blue from yellow. The legend, the labels and the
table say the same without colour.

## The desk

The home page and the page of a file draw their own charts (`components/desk/`), without ECharts: one
line over time, bars and the days of the week, in plain HTML and SVG, so that they are there with the
page and fit a phone. Their numbers come from `GET /datasets/{id}/dashboard`, by the same engine. The PDF
report draws its charts itself too (`app/reports/pdf.py`).

## Speed

Measured on the development machine, one request at a time, calculation only:

| Rows | Charts | Time | Peak memory |
| --- | --- | --- | --- |
| 100 000 | all calculations | 0.6 – 1.4 s | 140 MB |
| 1 250 000 (about 50 MB) | all calculations | 3.5 – 5.0 s | 290 MB |

Charts share the analysis limits: two calculations at a time per server, 60 seconds and
384 MB each. A third at the same moment is answered `analysis_busy`.
