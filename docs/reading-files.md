# How a file is read

A shop's file is seldom a clean table. It has a title, a total at the bottom, money written as
`52 000,00 so'm`, a sheet for each month. Read as it stands, such a file gives a sum that is wrong
and looks right. Since 2026-12-25 the way a file is written is understood in one place, when its
[index](architecture.md#decisions) is made. The table, the profile, charts, analyses, questions,
cleaning, reports and the independent check all read that index, so they agree.

Three rules stand above the others:

- **No number is better than a wrong one.** What can be read in two ways and cannot be settled stays
  text, and a sales report then says that it found no amount.
- **Whatever was concluded is told.** Each conclusion is a note: on the dataset's page, on the report
  form, in the report. A note is sure, or it asks the reader to check.
- **The original is never changed.** A cleaned copy is written by this product, so it is taken cell by
  cell, without any of these rules.

## What is understood

| In the file | What happens |
| --- | --- |
| CSV in UTF-8, or in Windows-1251 as a Russian-language Excel saves it; `;`, `,`, tab or `\|`; a first line `sep=;` | Read. Other old encodings are refused (`not_utf8`) |
| Lines above the table: a shop's name, a period, empty lines | Left out. The row that names the columns is looked for among the first 30 |
| `52 000`, `52 000,00`, `52'000`, `52,000.00`, `52.000`, `1.234,50`, `52 000 so'm`, `$12.50`, `-` for nothing | Read as numbers when nine of ten filled cells allow the same reading |
| A few prices or sums are words: "kelishilgan", "qarz" | The column stays text, as it is in the file. The money is counted from its numbers, in a column of its own (`Narx × Soni`, or `Summa (123)`), so only the rows with a word are left out. How many they are, and what one of them says, stands under the sum on the desk and in the report |
| `2 ta`, `10ta`, `1,5 kg`, `3 шт.` in a column of quantities | The number. Only units that goods are counted or weighed in, and only under a name such as "Soni" or "Kg"; `500 g` beside kilograms stays text |
| The date stands only on the first row of its day, or in merged cells | The empty cells under it get that date, and the note asks. Only when a third or more are empty, the first is not, the dates follow one another without being repeated, and there is no other date in the table. In a sorted sheet the sales without a date come last: those stay empty |
| `Non`, `non` and `NON `, `yogʻ` and `yog'` in one column | One name in every calculation: the one written most often. The table shows the cells as they are, and a filter by any of them finds all. Not for codes, nor for a column of more than 5,000 different texts |
| `52.000` or `52,000`, which may be fifty-two | Decided for the whole column: by its other cells, by its name (money, weight, quantity) and by whether the numbers end in zeros. Thousands of pieces of money are likely, thousandths are not. `525` beside `2,617` is a price that has no thousands, so the other one has them. If something still speaks against it, the note asks |
| Two currencies in one column | Left as text: they must not be added up |
| `24.12.2026`, `24/12/2026`, `4.12.26`, `24.12.2026 14:35`, `12/24/2026`, `24 dekabr 2026`, `24 дек. 2026 г.` | Read as a date. Whether the day or the month comes first is decided for the whole column; when no day is above 12, the day is taken first and the note asks |
| `2026-10-31T20:00:00Z`, `2026-10-31 20:00:00 +0300`, `… UTC`: a time with its zone, as web shops and bots save it | Told in Tashkent time, and the note says so. The first of these is one in the morning of 1 November, and counts for November. A day saved as its midnight (`2026-10-31T00:00:00Z`) stays that day |
| "Jami", "Итого", "Total", "Un jami", "Jami oktabr" and their numbers | Left out, and compared with the sum of the rows they stand under. If they disagree, the note says so |
| A total without a label, or goods called "Colgate Total" | Told apart by the numbers, the empty cells and the other rows. When that is not enough the row stays and the note asks |
| Payments, profit and signatures under the last total | Left out |
| Sheets with the same columns | One more sheet joins them, with the name of the sheet as its last column. Sheets that repeat others ("Jami", "Oktabr (2)") are not joined |
| A price and a quantity, but no column for the money of the sale | One more column, `price × quantity`, marked "Calculated". It is not in the file, is not counted among its columns and is not saved by Cleaning |
| A row under the names that numbers the columns, `1, 2, 3, 4…` | Left out: it is no sale |
| Days, weeks or months side by side, a column for each | One more sheet, with [a row for each day of each good](#days-side-by-side) |

Names are understood in Uzbek (today's Latin letters, Cyrillic, and the letters of the 2026 law), in
Russian and in English: `Do'kon`, `Дўкон` and `Dökon` are one word.

## Days side by side

Many people keep sales as on a wall calendar: a row for each good, a column for each day.

| Tovar | Narx | 01.12.2026 | 02.12.2026 | 03.12.2026 | Jami |
| --- | --- | --- | --- | --- | --- |
| Non | 4 000 | 12 | 9 | | 21 |
| Sut | 12 000 | 3 | yo'q | 5 | 8 |

Everything that counts sales goes by rows. So the sheet is written out once more, as one called
"Savdo (kunma-kun)": a date, the good, the price, the pieces, the money. A cell with nothing in it makes no
row. The sheet of the file stays as it is and can still be looked at, but nothing is calculated from it.

| Question | How it is settled |
| --- | --- |
| Which columns are days | At least three in a row (two months are enough) whose names are dates, days of a month, weekdays, weeks or months, in Uzbek, Russian or English, one after another. Shoe sizes and shops called "1, 2, 3" are not |
| Which month and year | From the names themselves, from the name of the sheet or of the file, from the title, or from the day on which the file was sent. When it is not written in full, the note asks |
| Pieces or money | By what proves it: a column of sums beside the days, a total under them, the same goods in money below. Without a proof, small whole numbers beside a price are taken for pieces, and the note says that this was a guess |
| Neither, such as prices of other days or a bank's "Loans, Deposits, Clients" by months | No money. The column is called "Natija" and the person chooses |
| The same goods once more in money under the pieces | Counted once |
| Sums beside the days ("Jami") and under them | Not counted with the days, and compared with them |
| A word under a day: "yo'q", "bayram" | Not counted. How many there are stands under the sum on the desk |
| A sheet for each month with its days from 1 to 31 | Put together, each day with its month |

A row is then **what came of one good on one day, not one sale**. So the desk, a report and the assistant do
not say how many sales there were, nor what an average sale is: the file does not know. Where the columns
are months, nothing is said about days or weeks, and the last month is not put beside a whole one if it had
not ended when the file was sent.

## Which column is the money

The first number column with a known word in its name used to be taken. Now all of them are weighed:

1. The numbers decide first. A column that is price × quantity on nearly every row, less a discount or
   with a tax if there is one, is the money of the sale, whatever it is called.
2. Then the names: "Jami summa" is money, "Sotuv narxi" a price, "Savdo raqami" a number, "Jami soni" a
   quantity, "Kelish summasi" what the shop itself paid. "Cost" is that too when it stands beside a price.
3. If neither settles it, the calculated column is taken, or the only payment, or a price where there
   is no quantity. The form then asks the person to look at it.
4. If the money is there but could not be read, nothing weaker takes its place.

A report and a new chart both start with this column, and the person can choose another.

## Which sheet a report is about

The one that joins the months, if there is one. Otherwise the first sheet that has the money of
sales: one called "Sotuv" before others, and "Kirim" or "Qoldiq" last. The report names the sheets it
leaves out, and the form lets the person choose another. The desk, a new chart and a question to the
assistant begin with the same sheet.

## What "verified" means now

The independent check calculates every number a second time. It proves the arithmetic. It cannot tell
whether `52.000` was fifty-two or fifty-two thousand. So a part of a report that rests on an unsure note
is **partly verified**, with the reason `reading`, although its arithmetic matched. On the form the
person can tick that they looked at it and it is right; then the report is verified and says so.
Single analyses and answers to questions still say only that the arithmetic matched.

## What is not understood

| In the file | What happens |
| --- | --- |
| Under each day two columns (pieces and money, or came and left); rows such as "Kirim, Chiqim, Qoldiq" for each good; the same days twice in one row; two tables beside each other | Not written out: no amount is found, and the report says so |
| Rows that are days, with a column for each good or each shop | Rows with dates and several columns of numbers: the person chooses one of them |
| Names of columns in two rows, or no names at all | The first row is taken for the names. Without names no amount is found |
| Groups of an accounting program whose own row has no word such as "Jami" | Counted as a sale. Noticed only if the file has a total at the end: it then disagrees, and the note asks |
| Notes in the middle of a table | They stay as rows without numbers |
| A CSV cell that starts with a quoted word and goes on after it, `"Baraka" do'koni`. Excel saves it as `"""Baraka"" do'koni"`, which is read | The file is refused, with a sentence about its quotes: guessing could join rows |
| `12 %`, `52 ming`, `5 kg` under a name that says nothing of a quantity; dates kept as Excel's day numbers | Stay text, or a plain number for the dates |
| A few words among the dates or in the cost of the goods | The column stays text: there is no line by days, or no profit. Cleaning can convert it |
| A time from another zone that does not say so, or only names it (`18:40 MSK`) | The first is taken for the shop's own time: nothing in the file shows it. The second stays text |
| UTF-16 text; the letters қ, ғ and ҳ, which Windows-1251 does not have | Refused; or already lost as `?` when the file was saved |
| One product written as Shakar, Шакар and Şakar | Three products. A question about sugar counts them together ([names](analyst.md#names-in-a-question)) |
| More than 5,000 rows with a total's label | Those after them are kept, and the note asks |

## How well it does

Invented data only; no real shop file was at hand. The scripts are kept beside the lab, in
`C:\dev\dataanalix-lab\file-exam`. Each result is compared with a calculation written separately.

| Check | Before | Now |
| --- | --- | --- |
| One shop's 600 sales saved in 38 ways | 14 right totals, 13 wrong, 11 without an answer | 38 right, 0 wrong (2026-12-27) |
| 5,000 random files: language, separator, notation, dates, order and names of columns, totals, notes above and below | not measured | 0 wrong; 13 without an answer; 618 right, with a request to check something |
| 3,600 other random files (2026-12-27) | 1 of the first 600 wrong: prices such as `2,617` and `525` in one column | 0 of the other 3,000 wrong; 2 without an answer; 390 right, with a request to check |
| 35 files made to mislead: goods called "Total", receipt numbers, stock lists, prices in dollars | not measured | 0 misread |
| 807 random files whose times carry a zone, in eleven ways: the sum of each month and day | no months at all | 806 right, 0 wrong; 1 asks which comes first, the day or the month (2026-12-26) |
| 33 tables with days, weeks or months side by side, some with a trap in them (2026-12-27) | no answer, or the prices added up as if they were sales | 27 right, 0 wrong; 6 without an answer, because the file does not have it (no prices, only prices, a bank's indicators, shoe sizes) |
| 432 sums, means, shares and rankings, both ways of calculating | 0 wrong | 0 wrong |
| Shops in which nothing changed: how often the report says "rose" or "fell" | 120 of 120 | 80 of 5,400 (1.5 %) |
| The same shops: an incomplete week called the weakest | 119 of 120 | 0 |

A plain file is read as fast as before: 1.4 s for 300,000 rows, 4.6 s for 50 MB. Money or dates that
have to be put into the standard form take 2.8 to 5.7 s for 300,000 rows. Looking for names written in
several ways takes a second of that (2026-12-27: 300,000 rows, four columns of text).

## Code

| Part | Where |
| --- | --- |
| Letters of three alphabets; what names say | `analysis-engine/src/dataanalix_engine/letters.py`, `names.py` |
| Numbers and dates of a column | `reading.py` |
| Header and total rows | `layout.py` |
| Days side by side: which columns, which dates, pieces or money | `across.py`; files kept by months: `months.py` |
| Writing such a sheet out by rows; putting months together | `services/api/app/preview/unfold.py`, `together.py` |
| The money of a sale | `amounts.py` |
| Putting it together while the index is made; one name written in several ways | `services/api/app/preview/index.py` |
| What every calculation reads, and by what name a filter asks | `services/api/app/analysis/source.py` |
| Columns, sheet and notes of a report | `services/api/app/reports/detect.py`, `reading.py` |
| "Rose" and "fell" | `services/api/app/reports/change.py` |

The version of these rules is a part of an index's name (`VERSION` in `index.py`), so an index made by
older rules is never used. Raise it when a rule changes. Profiles and stored calculations carry it beside
the version of the engine: with other rules the same sheet may hold other numbers, so a report does not use
an old result again.
