# Several files made into one

"Combine files" is on the list of files and in the menu of a file (`/datasets/combine`). It answers two
needs that an owner otherwise solves in Excel by hand:

- **Rows one under another**: October, November and December become one file.
- **Columns added by a name**: a price list gives its costs to the sales, and the desk can tell the profit.

The site chooses the way, says what it did, and shows it before anything is saved. The result is a new file;
those it was made from stay as they are and may be deleted afterwards.

Code: `services/api/app/combining/` (the rules), `apps/web/src/components/combine-workspace.tsx` (the page).
[API](api.md#combining-files).

## Rows one under another

| What it meets | What it does |
| --- | --- |
| The same column with the same name | One column, in any order, whatever the capitals |
| "Tovar" here and "Mahsulot" there | One column, because both are what the desk takes for the product. The page lists such pairs, and one tick undoes it |
| A column that one file does not have | Empty cells in its rows |
| Numbers in one file, words in the other | The column stays text, and the page says so |
| Files whose columns have little in common | Joined only after a warning |
| The same row in two files | Counted. When at least half of the rows that could be repeated are, the files overlap, and each is kept once. Otherwise all stay, because one thing can be sold twice in a day. The person can choose the other way |

A row counts as repeated only beyond what one file has of it by itself. With a tick, each row says which file
it is from.

## Columns added by a name

The two columns that tie the files are found by what stands in them: the list names each thing about once,
and at least 3 in 10 rows of the sales find theirs. Capitals, spaces and the kinds of apostrophe do not
matter; a different spelling does.

- **There are never more rows than before**, so no sum can grow by a list that names a thing twice.
- A name with two different values in the list gets neither. The page names it.
- A name that is not in the list gets an empty cell. The page counts the rows and names the first ten.

## Limits

- 2 to 12 files at once; exactly two for adding columns. The result may be as large as any upload.
- From an Excel file the sheet that its desk shows is taken.
- One column ties two files. A list with one price for each branch needs a column that has both.
- The new file does not follow the old ones: when December gets more rows, it is made again.
- Tried on invented files only.

## Tests

`services/api/tests/test_combining.py` (the rules), `tests/integration/test_combining_api.py` (whole files,
files of others), `apps/web/tests/combine-workspace.test.tsx` and `apps/web/e2e/combine.e2e.ts` (the page).
