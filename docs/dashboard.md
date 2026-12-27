# The desk: a file told in plain words

The home page and the page of a file show the same desk: what the file says, for somebody who has never
opened a chart. It is made by itself as soon as a file is there. **No AI takes part**, so everybody has it,
at no cost, and nothing leaves the server.

Code: `services/api/app/dashboard/` (the questions and the rules), `apps/web/src/components/desk/` (the
page). Address: `POST /datasets/{id}/dashboard` ([API](api.md#the-desk)).

## What it shows

| Part | What it is |
| --- | --- |
| Main figures | At most four: sales, profit, the number of sales, an average sale; or pieces and an average day. Beside a chosen time also the change from as many days before it |
| What matters | Three to six sentences, the most useful first: growing or falling, the profit and goods sold at a loss, the best seller, how few goods bring most of the money, goods that stopped selling, the best and the weakest day of the week, an unusual day, the week to come |
| Charts | Sales over time; goods, kinds, branches, ways of paying, sellers and customers, as far as the file has them; days of the week |
| Lists | Goods that grew and fell the most, and goods that stopped selling |

A press on a bar shows the whole desk for that branch, kind or product. The time can be chosen: all, the
last 7, 30 or 90 days, or own dates. A report takes the same days with it.

A list of goods without prices is told in **pieces**: how many were sold, which goods the most, how many to
expect in the week to come. Where the days or months of the file
[stood side by side](reading-files.md#days-side-by-side), nothing is said about the number of sales or an
average sale, because the file does not know them. A file kept by **months** speaks of months: one, three or
all of them, each beside as many before, and no weekdays, no average day and no week to come. If its last
month had not ended when the file was sent, that month is drawn as a part and compared with nothing.

A file that is not about sales gets a desk too: how many rows, the averages of its main numbers, and its
kinds of rows.

A question typed on the desk is about the sheet that the desk shows, and the ready questions under the box
are those that the file has the columns for.

## Why it changed

A button under the main figure asks "Why less?", "Why more?" or "What changed?". The time that was picked is
set beside as many days before it. For the whole file, or when it has too few days before the time that was
picked, the last weeks are set beside those before them; the answer says which days it is about. The answer has two halves that are never mixed (`dashboard/why.py`).

**From the file, by arithmetic.** Each list splits the same change, and the first two add up to it exactly:

| List | Parts |
| --- | --- |
| Fewer purchases, or smaller ones? | The number of receipts (or sales), and the average one |
| Prices, quantities or goods? | Goods sold in both times: dearer or cheaper, and more or fewer pieces. New goods, and goods that no longer sell |
| Which goods, branches, sellers … | What each brought more or less, the largest first, and a few that went the other way |

**What no file tells.** Beside it stands what went on in those days:

- Uzbekistan's calendar (`dashboard/calendar.py`): the public holidays with the days of buying before them,
  Ramazon and the two hayits. Those follow the moon: 2024 to 2026 as announced, 2027 marked as approximate,
  and no later year is known.
- Days without a single sale, in this time and in the one before.
- **What the owner writes**: repairs, a promotion, a new shop next door. A note has a first and a last day and
  is kept with the file (`datasets.day_notes`, at most 50). A cleaned copy and a combined file take the notes along.

Where a holiday or a note covers at least three days, and as many are left outside it, the page also says what
a day sold inside and outside. It never says that one caused the other, and a line under it says that it does not
prove it. Weather, prices of others and the news are not looked up.

## How it is made

1. The columns that matter are found by what stands in them and what they are called
   ([how](reading-files.md#which-column-is-the-money)), in Uzbek, Russian and English. The person can put
   them right at the bottom of the desk, where only the doubtful ones are asked about first. What they say
   is kept with the file (`dashboard/choice.py`, `datasets.desk_choice`): the desk, the reports, the
   assistant, calculations with a profit and a cleaned copy all go by it, until the choice is given back to
   the site. Only what was corrected or confirmed is kept. Each column is kept with its name, so that newer
   rules for reading a file cannot put another column in its place.
2. A handful of questions goes to the analytics engine: totals for each day, and for each product, branch
   and so on. **Each answer is calculated once more by the independent verifier**
   ([verification.md](verification.md)); one that fails is not shown. The page says how many were checked.
3. The rest is read from those answers by fixed rules, in `derive.py`. They give codes with numbers; the
   page puts them into the reader's language.

**The profit** is a column of the file, or `amount − cost × quantity` for every row when there is one column of
costs; without the quantity when the cost is that of the whole sale, which the first rows tell. Costs that
cannot be true give no profit (`dashboard/source.py`). A sale whose cost is not written is in no profit: the
desk says how many there are, and then shows no percentage of the sales and no change from before, because the
two sums are not about the same sales. The AI assistant answers questions with
[the same column](analyst.md#profit).

Apart from the choice of columns and the notes, nothing is stored. Answers are kept in the server's memory for a while, by the content of the file.

## The rules

| Sentence | When it is said |
| --- | --- |
| Growing, falling, no clear change | By the rule of the reports ([which](reports.md#growing-and-falling)): whole weeks or months only, and only when chance alone would seldom do it |
| Goods sold at a loss | The profit of the goods is below zero. The profit is a column of the file, or worked out from the price they were bought at |
| Few goods bring most | At least 10 goods, and half of them or fewer bring 80 % of the money |
| Stopped selling | Sold before, and not once in the last 28 days (14 or 7 in a shorter file) |
| Grew, fell | Against as many days before; a change of at least a tenth, and big enough to matter to the shop |
| The best and the weakest day of the week | Each weekday at least three times, and the best brings a fifth more than the weakest |
| An unusual day | Far from what the same weekday usually brings; the last day of the file is not called low, because it is often not over |
| The week to come | Each day as the average of its last four. The same method is tried on the weeks that are already known; when it was off by more than 40 %, nothing is said, and otherwise the page tells how far off it was |

Where a file is too short for a rule, nothing is said. A first or last week that the file covers in part is
left out of comparisons.

When a whole calendar month is picked, it is set beside the month before it, as in a report, and not beside as
many days. Up to two days off at the start of that month do not make it a part of a month.

A file kept by months is compared by whole months. If the last one had not ended when the file was sent, the
two before it are set side by side, and goods that sold in it are not called asleep. The panes say which
months they are about: "November 2026, compared with October 2026".

## Limits

- One request has 8 seconds. What is not ready by then comes with the next one, and the page fills up: a
  shop's file takes about a second, a file of 200,000 rows (16 MB) about half a minute in all.
- At most 1,000 goods are compared one by one. With more, "stopped selling" is not told, because the list is
  not whole.
- The currency is not known: amounts are shown as the file has them.
- It is about what the file says. Goods in stock, debts and costs are known only if the file has them.
- The rules were tried on invented shops only. No shop owner has used the page yet.

## Tests

`services/api/tests/test_dashboard_units.py` (the columns, the rules, the profit), `tests/test_why.py` (why it changed),
`tests/integration/test_dashboard_api.py` (whole files, a file of somebody else),
`apps/web/tests/desk*.test.tsx`, `apps/web/tests/why.test.tsx` and `apps/web/e2e/workspace.e2e.ts` (the page).
