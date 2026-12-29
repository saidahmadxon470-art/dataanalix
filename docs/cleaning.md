# Cleaning, and empty cells

The original file is never changed. Steps are chosen, their effect is shown, and only then a cleaned copy is
saved beside it ([API](api.md)). Code: `services/api/app/cleaning/`, rules for one cell in
`analysis-engine/src/dataanalix_engine/cleaning.py`.

## What the site does with empty cells without being asked

- An empty cell, one with only spaces and a stand-in (`N/A`, `null`, `-`, an Excel error) are not a number and
  not zero. Sums and averages go without them, and the answer says how many were left out.
- The "Columns" tab counts them for each column.

## What is put back

"Mend everything" on the cleaning page takes away extra spaces, empties the stand-ins, removes repeated rows
(only when something like a receipt number tells rows apart), and then fills the empty cells **that the file
itself can tell** (`gaps.py`):

| Empty | Taken from | Proven when |
| --- | --- | --- |
| Sum | price × pieces | the rule holds in 98 of 100 filled rows, and at least 5 different values follow it |
| Price or pieces | sum ÷ the other one | the same; half a piece among whole ones is not written |
| Day, branch, way of paying | the other lines of the same receipt or order | at least 5 receipts have 2 or more filled lines and 98 of 100 of them agree with themselves; a receipt whose lines differ gives nothing |
| Kind of a good, its unit, its supplier | other rows of the same good | 98 of 100 repeated names always have one value, and it is not a column that says nearly the same everywhere |

The first 20,000 rows are the proof; at most 12 columns of numbers and 12 of text are looked at. One value can
make another known (the price, then the sum), so it is looked at again, three times at most.

A discount given in one sale of a hundred does not stop the first rule. If exactly that sale has no sum, the
one put back is without the discount.

## What is left to the person

Without a receipt number nothing tells which day or which branch a sale was, nor its price when the sum is missing too. The page says so,
names the column, and advises to leave it empty. The person may choose otherwise: 0, the average, the middle
value, the usual value of the same good, the most frequent one, the one above, "Unknown", or no such rows at
all. Every one of them but the last is a guess, and the page says that too.

## All at once, the analyst's way

One button fills every column that is left (`gaps.advised` says how, `cleaning-workspace.tsx` adds the steps):
rows without a sum, amount or payment are removed, since an invented sum would be money nobody paid; a
discount gets 0, other numbers the middle value, text "Unknown", a date the one above. Columns of codes are
left empty. These are habits and not facts: the preview shows them before anything is saved, and the original
file does not change.

## Measured

A made-up file of 100,000 sales with 1 in 100 cells emptied in five columns (2026-12-27, on a busy laptop):
3,922 cells were put back, all 3,922 as they had been; 1,071 stayed empty (all the branches, and rows where two
of the three numbers were missing). Looking took 1.3 seconds. Real files have not been tried yet.
