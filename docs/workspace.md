# Workspace: projects, datasets, history, charts and activity

On the screens a project is called a folder and a dataset a file ([the words](i18n.md#the-words-of-the-site));
this page uses the names of the code.

What the screens do and the rules behind them. Endpoints are in [API](api.md#searching-filtering-and-sorting).

## Projects

- Create, rename (name and description) and delete. The project page shows its datasets,
  charts, recent analyses and activity; the list shows counts and the date of the latest
  activity (a change, an upload, a chart or an analysis), and can be searched and sorted.
- Deleting asks for confirmation and names what goes with it: how many files, cleaned copies, charts,
  calculations, conversations and reports, and only those that there are. It cannot be undone.
- The first file makes a folder by itself, so that nobody has to think of one before seeing anything.

## Datasets

- Every dataset shows file name, format, size, upload date and status. An **original** is
  what was uploaded; a **cleaned** version points at its original (`parent_id`) and says so.
  The original shows how many cleaned versions, charts and analyses stand on it.
- Rename changes only the name. The file, its checksum and its owner never change.
- Deleting a dataset asks first and says in the same way what goes with it.
  Deleting a cleaned version leaves the original untouched.

## Analysis history

- Completed, failed and not-finished runs are separate filters; each carries its own badge.
  Only a run that really succeeded is shown as succeeded. A failed run shows its reason and no
  result; a run that was never finished says so.
- A run opens on its own page with what was asked and, for a success, the result exactly as
  it was stored, in plain words and as a table. Results are not recalculated. One that an older version
  stored in another shape says that it cannot be shown.
- Chart drafts are not runs: they are not in the history.

## Saved charts

- Listed with their dataset and project, searchable by name, dataset or project, filterable by
  type. A chart whose file is not ready says so. A chart cannot outlive its dataset: deleting
  the dataset deletes its charts, which the confirmation announces, so no chart points at
  nothing.

## Activity

The feed is read from the records that exist (new projects, uploads of originals, cleaned
versions and failed cleanings, analyses, charts), newest first, only the caller's, with a
link to each. It is not a separate log, so it is exactly as accurate as its sources and an
entry goes away with its record. Who changed or deleted what is kept in `audit_logs`.

## Ready for later phases

`conversations` and `messages` are untouched; a conversation belongs to a project, so AI
conversations and Code Studio sessions can add their own lines to the activity feed and their
own history screen the same way (a branch in `services/activity.py`, a list that uses
`db/listing.py`).
