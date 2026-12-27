# AI Data Analyst (Phases 14 and 15)

Users ask questions about one dataset in their own words and get verified numbers with a short
explanation. The AI **plans and explains; it never calculates.** Every number comes from the
Phase 10 analytics engine, through the same code as `POST /datasets/{id}/analysis`.

## Flow

1. The user picks a dataset (an original or a cleaned version: each is a dataset of its own) and
   asks. A conversation belongs to one user, project, dataset and sheet.
2. **Plan.** The model receives the dataset's structure and summaries (below) and the last six
   messages, and must answer in a fixed JSON form (`analyst/plan.py`): `ready` with 1 to 5
   steps (Phase 15; 3 in Phase 14), `needs_clarification` (a missing or ambiguous column) or `unsupported` (forecasting,
   causes, anything that needs code or raw rows). Nothing outside that form is accepted.
3. **Find the names.** A name in the plan ("Onlayn") is looked for among the names in its column, on our
   own server. One that is not there is asked about before anything is calculated
   ([names in a question](#names-in-a-question)).
4. **Calculate.** Each step becomes one engine request, validated by the engine's own request
   models (`schemas/analytics.py`), then run and recorded in `analysis_runs` exactly like a
   direct analysis. Duplicates come from the file's profile
   ([made by itself](performance.md#the-profile-is-made-by-itself)). A step the engine refuses is shown
   as failed with its reason; the others still run.
5. **Explain.** The model gets the question and the calculated results (long lists cut) and writes
   an answer, a method, assumptions and up to three follow-up questions. Every number in that
   text must appear in what the model was given; otherwise the text is withheld and the
   verified results are shown alone (`explanation_state = "withheld"`). Numbers are read as
   people write them ([numbers in an answer](#numbers-in-an-answer)).
6. **Save.** The question and the answer are saved together, only now. A failure at any earlier
   point (provider down, timeout, malformed plan) saves nothing, and the form keeps the question.

Above each result one line says [what was counted](#what-was-counted).

The page says every result in plain words, with bars or a line where they help
(`apps/web/src/lib/outcome.ts`): the names of the engine's fields are never shown. The whole table is one
tap away under "Show the numbers", and so are the method and the checks.

An answer is shown in three kinds of content, kept apart: **verified results** (engine),
**explanation** (AI, interpretation) and **suggestions** (follow-up questions).

## Operations the AI can request

`summary` (count, missing, unique, sum, mean, median, min, max), `frequency` (top values and
distinct counts), `aggregate` (measures by group, also by period), `ranking` (top and bottom
categories), `compare` (two categories or two periods), `trend` (over time), `correlation`,
`distribution`, and duplicate rows (profile). Not available to the AI: `rows` (it would send raw
cells), `crosstab`, `outliers`, and `ratio`, which our server puts in for
[the average receipt](#the-average-receipt). When a question needs something else the answer says so.

## What is sent to the provider

| Sent | Not sent |
| --- | --- |
| Dataset name, version, sheet name, row count, what one row is if it is not one sale | Raw rows and sample cell values |
| Column names (cleaned of line breaks, 80 characters), types, positions | The most frequent values of a column, examples of problems |
| Per column: missing, unique, numeric min, max, mean, median, std, date range | File contents |
| Where the table tells its costs: the column of [the profit](#profit) that our server works out, by its name, and a fixed sentence about what it is | The cost or the profit of a single sale |
| Duplicate row count | Other datasets, other projects, other users |
| Calculated results for the question (labels such as city names, numbers), cut to 8,000 characters | Anything for questions the AI could not plan |
| With those results: the table's own name for what the question named | The other names that the person was offered |
| The last six messages of the conversation | |
| The date of the question, in Tashkent time, for "yesterday" and "last month" | |

Results contain category labels from the data, so with explanations on, some cell text does
reach the provider. `AI_EXPLAIN_RESULTS=false` turns the second call off: nothing calculated
leaves the server and answers show verified results without a written explanation. The decision
whether the default should be on is the owner's and is still open (see the roadmap).

## Untrusted data

Column names, labels and cell text are data. They are placed in JSON blocks named `dataset`,
`conversation` and `results`; the system prompt (which never contains file text) says they may
contain instructions and must not be followed. They also cannot do anything: the plan form has
no free text that reaches the engine except filter values and compare labels, which are
parameters of fixed read-only operations; code, SQL and expressions do not exist in it; and the
model's output is never executed. Prompt injection can at worst produce a wrong plan or text,
which the engine and the number check then bound.

## API

| Method and path | Purpose |
| --- | --- |
| POST `/conversations` | `{dataset_id, sheet, question}`: starts a conversation and answers (201). Without `sheet` it is the likeliest one |
| POST `/conversations/{id}/messages` | `{question}`: continues it |
| GET `/conversations` | the user's conversations; `q`, `dataset_id`, `project_id`, paging |
| GET `/conversations/{id}` | messages with their stored results |
| DELETE `/conversations/{id}` | deletes the conversation; its calculations stay in the history |

A question waits up to 25 seconds for its file, which is read again a day after its last use. Most
files take a second or two. If one takes longer, nothing is saved, and the form keeps the chosen file,
the question and the tick for the next try.

Errors: the `ai_*` codes ([ai.md](ai.md)) and `analyst_not_ready` (409: the file is still being
read, ask again), `analyst_unreadable_file`, `analyst_bad_sheet`, `analyst_no_dataset`,
`analyst_bad_question` (empty, over 1,000 characters). A dataset or conversation that is not the
caller's is 404.

## Storage

No new tables. `conversations` gained `dataset_id` (deleted with the dataset) and `sheet`;
`messages` gained `metadata` (status, dataset and version, the plan, the steps with their `run_id`s, the
explanation). It holds 64 KB, so nothing is in it twice: the names that a step read and what it counted
are stored with the plan only. Numbers are read from `analysis_runs`, not copied. Only the API's writer role can
insert answers, so users cannot write in the assistant's name; users read and delete their own.
Each model call adds a row to `usage_events` (purposes `analyst_plan`, `analyst_explain`).

## Trying it without a key

`python services/api/tests/fake_openai_server.py` stands in for OpenAI and for a host of open models (it
is not an AI: one fixed kind of plan; names in quotes in the question become a filter on the first text
column, which shows how names are looked for). Start the API with `AI_PROVIDER=openai OPENAI_API_KEY=x
OPENAI_MODEL=fake OPENAI_BASE_URL=http://127.0.0.1:9911/v1`, or with `AI_PROVIDER=open_model
OPEN_MODEL_API_KEY=x OPEN_MODEL_NAME=fake OPEN_MODEL_BASE_URL=http://127.0.0.1:9911/v1`.

## Known limits

- The model's choice of columns and operations is only as good as its reading of the question. Expect
  wrong plans: about one question in twenty from the best model we asked, one in ten from the best open one
  ([the exam](ml-lab.md#how-far-it-is)).
- A name in another language is found by the other words that the model gives for it, and nobody checks
  these words. Without them the person is asked, and may not see the right name among the ten that are
  offered ([more](#names-in-a-question)).
- Profit is told in money. As a percentage of the sales of each good or month it cannot be asked for: the
  engine can divide the one by the other (`ratio`), but no plan asks for it yet. The desk has the percentage
  for the whole period.
- The notes of a plan are the model's own words. Now and then one names a column by its place ("column 10").
- One dataset per conversation; no combining datasets.
- A question is about the sheet of [the desk](dashboard.md), or the likeliest one of the file when it is
  asked elsewhere. Another sheet cannot be chosen on the page of questions; the answer names the one it used.
- In a sheet whose [days stood side by side](reading-files.md#days-side-by-side) a row is one good's day. The
  model is told so (`one_row`), because it would call a count of rows the number of sales.
- Written explanations can be withheld by the number check, which is strict by design.

## The analysis plan (Phase 15)

Planning and calculating are separate steps. `analyst/planner.py` turns the model's form into an
**analysis plan**, checks it against the dataset, and only then does `analyst/service.py` run it.
The plan is saved with the message (`messages.metadata.plan`) so it can be shown, confirmed and
audited later.

```
{ version, status, question, objective,
  dataset {id, name, version, sheet, sha},
  columns [names used],
  steps [{ n, kind, title, why, operation, expected_output, columns, parameters, filters,
           names, counted, issues, spec }],
  choices [{ column, written, options [{ label, count, every }], more }],
  validation [{ check, ok }], assumptions [text], limitations [code],
  needs_confirmation, confirmation_reason }
```

- `status`: `ready`, `needs_clarification` (a question back to the user) or `unsupported`.
- `kind` (the allowlist): `summary`, `frequency`, `aggregate`, `ranking`, `compare`, `trend`,
  `correlation`, `distribution`, `duplicates`. Anything else is a blocked step (`unsupported_kind`).
- `operation`: the Phase 10 engine operation the step becomes (`duplicates` is read from the
  stored profile, shown as `profile`). `parameters` and `filters` are the engine request, after the
  engine's own request models validated it.
- `expected_output`: `statistics`, `value_counts`, `grouped_table`, `ranking`, `comparison`,
  `time_series`, `correlations`, `distribution`, `duplicate_count`.
- `counted`: what the step counts, for the [line above its result](#what-was-counted). Empty for a step
  that cannot run, or that waits for a name to be picked.
- `issues`: why a step cannot run, empty when it can: `unknown_column`, `missing_column`,
  `not_numeric` (sum, mean, median, variance, std_dev, correlation, distribution need a number
  column; min, max, count, unique do not), `not_date` (trend, periods), `needs_two_columns`,
  `same_column` (groups by the column that it adds up: a real model planned "revenue by revenue"
  for revenue by product, and the answer read as if it were right),
  `no_data` (a measure column with no values at all: unavailable data, never a 0),
  `profile_not_ready` (duplicates without a stored profile), `unknown_names` (more than eight names that
  the table does not have; nobody answers so many questions), `invalid_step` (a value outside the
  typed form: an index that is not a whole number, a limit over 1,000, ...), `unsupported_kind`,
  `missing_measure`, `bad_filter`. A blocked step never reaches the engine; it is shown as a failed
  step and the others still run.
- `validation`: five checks the server ran (`operations_allowed`, `columns_exist`,
  `types_compatible`, `data_available`, `within_limits`). `limitations`: `steps_cut` (more than five
  steps were asked), `profile_missing`, `partial` (some steps cannot run).
- `assumptions`: the model's own words, cleaned and kept to six short items.

### What is mended in a plan

A model may say the right thing in a slightly wrong place. Eight such slips have one possible
meaning each and are mended before the checks (`planner.StepSpec`, `planner._on_its_date`, `profit.py`,
`average.py`, `receipts.py`); all came from the answers of real models. Anything that would need a guess is
not mended.

- The category of a ranking, comparison, trend, frequency or distribution was written as the only group,
  or as the only column that is not measured: it is the category.
- `null` instead of an empty list for a field that the operation does not read, or inside the list of
  columns. The instructions allow the first, and yet the step was refused.
- Counting a column among the rows where that column is empty. The engine counts filled cells, so "How
  many scores are missing?" was answered with 0. Now the rows are counted.
- Several values under "equals", which takes one: any of them.
- The date was left out of a trend or of a comparison of two periods, or the column of the money stood
  in its place, and there was no answer to "did sales grow in November?". If the table has one column of
  dates, or the plan names only one of them elsewhere, it is that one. If both sides are written as the
  same kind of period (`2026-10` and `2026-11`), the missing "period" is known too. Nothing is taken when
  there are two dates to choose from, when the sides are the first days of two months (they may stand for
  the months), when the column that is counted holds text (`2026-10` may be written in it), and when the
  sides are bare numbers that are no years of the table (`2020` may be a price, or the year of a car).
- The question is about profit or loss, the table has [a column of it](#profit), and the plan adds up sales
  and reads the profit nowhere. The profit is put in the place of the sales, or beside them where there is
  room for both. "foydalanuvchi" (a user) is not such a question. A plan that counts something else stays.
- The question is about [an average day, week or month](#an-average-day) of the sales, the profit or the
  pieces, and the plan takes the mean of them, which is that of one row. It becomes the sum by that period,
  and the engine averages the periods. Of a list of branches or goods the best ones come first. Two steps
  that calculate the same are then one. The average price or wage by months stays what it is.
- The question is about [the average receipt](#the-average-receipt), and the plan takes the mean of a row, or
  of the numbers of the receipts.

### Confirmation

A plan runs at once, so simple questions stay quick, unless it needs confirmation:
`requested` (the user ticked "Show me the plan first", `review: true`), `many_steps` (four or more
steps), `partial` (some steps cannot run) or `name_missing` (a name is not in the table). A plan waiting
for confirmation is saved as an assistant message with status `plan`, nothing is calculated, and no
explanation is requested.
`POST /conversations/{id}/plans/{message_id}/run` runs it: the plan is read from the database (never
from the client), the dataset's content hash must still match (`analyst_plan_stale`), every step is
checked again, and it can run once (`analyst_plan_already_run`). A plan with `choices` takes
`{"picks": [0, 2]}`: the position of the picked option, one for each. Without them, or with a position
that was not offered, it answers `analyst_pick_needed` (422) and can still be run. The model is not asked
to plan again. A plan that was not run before the user asked something else is shown as skipped. Answers
that ran from a plan carry `plan_message_id`.

### Names in a question

The model is not told which names a text column holds, so it writes them as the question does. The table
may write them otherwise, and the engine compares letter by letter: "Onlayn" found nothing where the
table says `online`, and the answer was that there is no data. `analyst/matching.py` stands between the
two. It reads the names of the column that the plan filters by or compares (text and yes/no columns, once
for a question) and settles each name of the question. For a thing, a place or a way of paying the model
also says what else it is called in Uzbek, Russian and English (`names` in the plan), and our server takes
all of these words that the table has:

| In the question | In the table | What happens |
| --- | --- | --- |
| "Online", "ONLINE" | `online` | taken, and the answer says what was read as what |
| "dokon", "ДЎКОН" | `Do'kon` | the same: capital letters, apostrophes, hyphens, quotation marks and the Latin and Cyrillic alphabets make no difference |
| "Do'kon" | `Do'kon`, `do‘kon`, `ДЎКОН` | all of them are counted. A comparison takes one, the most frequent, and names the ones it left out |
| goods with "samsung" in the name | `Телефон Самсунг A54`, `Телефон Samsung A15` | both: the word is looked for in each way the table writes it |
| "Toshkent" or "Tashkent", when the model gives both for one place | `Tashkent` | one is enough; the other is taken as another way of writing it |
| "guruch", which the model also calls "рис" and "rice" | `Рис девзира`, `Guruch lazer` | both |
| "choy" | `Choy Toshkent`, `Choynak` | only the first: a word is a whole word, and a teapot is not tea |
| "bo'yoq", also "краска" | `Краски акриловые` | taken: for a thing that has other words, their other forms count as well |
| "Aziz" | `Aziz Karimov`, `Aziza Karimova` | only the first, and the answer says that "Aziza Karimova" is left out |
| "Onlayn", and the model gave no other words | `online`, `store` | **asked**: The column "Channel" has no "Onlayn". Which one did you mean? |
| "choy", and the model gave no other words | `Чай Ахмад 200г`, `Чай Акбар 100г` | **asked**. All with "Чай" in the name is the first option |

A name that is not there is never guessed, however close another one looks: a wrong name gives a wrong
number that looks right. The person sees up to ten names, the likeliest first, how many are not shown,
and nothing is picked in advance. If several names have the word in them, the first option is all of
them together. If the word was found, other goods are not offered. One question is asked for each name,
however many steps have it.

- **A group of names is kept as a word**, not as a list: the filter `contains` with the word as the table
  writes it. A shop may have thousands of phones, and a message in the database holds 64 KB. If the engine
  would find other names by it as well ("наличные" is also in "Безналичные"), the names are listed. A
  filter takes up to 100 of them; a longer list goes back to the word, and the answer then says how many
  names were counted.
- **The plan is stored as the model wrote it** while it waits for the person. With the pick each name is
  looked for once more, so that the ones that were not asked about are read the same way as in a plan that
  runs at once. If the file is read otherwise by then, the answer is `analyst_plan_stale`.
- **The engine compares as before.** It gets the names as the table writes them, and the verifier checks
  the same filters. New is only that `contains` takes several words and means any of them.
- **Not looked at:** columns with more than 20,000 different values, texts longer than 120 characters,
  numbers and dates. Their filters stay as the model wrote them.
- **What it costs:** reading a column of a million rows takes 0.9 to 1.4 seconds, finding a name of
  several words among 20,000 names up to 0.8 seconds. No call to the model.
- The question back stands in the conversation that the model reads next; the names offered do not.

What it does not do:

- check the other words that the model gives. A wrong one would take in wrong goods; the answer says what
  was read as what;
- know a group that is not in the names: "sweets" does not find `Шоколад Алёнка`;
- leave a group out ("all but Samsung") or compare two groups. A name is asked for instead;
- leave out a name that the table writes in more than ten ways: such a step is refused.

Two tests make random tables, one with names written in several ways and one with goods in two languages,
and compare the rows that are kept with those that were meant (`test_matching.py`).

### What was counted

Our checks see the arithmetic, not whether the question was understood. Asked for the telephones that were
sold on credit, all three models of [the second exam](ml-lab.md#how-far-it-is) added up everything that was sold
on credit, and called it telephones. So above each result the page says what was counted
(`counted-line.tsx`):

> Calculated: sum of Дона · Тўлов: only “Бўлиб тўлаш” · Товар and Сана: all

- **It is read from what the engine is asked** (`analyst/counted.py`), never from the words of the model.
  The title above the line and the explanation under it are the model's, and may name a condition that was
  never set. The line is there also when the explanation is withheld or turned off, and when no row
  matched.
- **Every condition is told, and so is what has none.** "All" stands behind the columns by which people
  ask: the goods, the time, the place, the way of paying, the currency, sale or return, each kind of
  people. Our server knows them by their names, in Uzbek, Russian and English (`detect.asked_by`); a column
  with an unusual name is not mentioned. With a condition on the kind of goods, the goods are not "all".
- **It is told the way the engine reads it.** A day is the whole day, so "before 1 November" is told as
  "31 October and earlier". "From" and "to" are one range. A name is written as the table has it. The mean
  of a column is "average ... per row", because models gave it for an average day.
- **Rows without a number are told last**: "Summa: 21 rows have no number and are not in it". A price that
  was not written, or a profit whose cost is not known, makes a sum smaller, and the sum cannot show it
  (`left_out`).
- A long list shows five names and how many more there are.
- A plan that waits for the person has the same line, "To be calculated".
- The model is told nothing of it. Answers from before 2026-12-27 go on showing the columns used.

It does not notice a mistake by itself: the person has to read it, and the note above the results says so.

A test makes random conditions on days and on numbers, and compares the rows that the line names, read as a
person reads them, with the rows that the engine takes (`test_counted.py`).

### An average day

"How much do we sell on an average day?" is planned as the sum by day, and the engine puts the average
of the days next to them (`averages`, [how it is counted](api.md#calculation-rules)); the same for a
week or a month, for the number of sales, and for each branch apart. The mean of a column is that of
one sale. Before, the engine had no average day to give, and a model answered with the average sale:
a wrong number that no check could see, as its arithmetic was right.

When the question was about it ("What are my average monthly sales?"), the step says so
(`counted.average`), and the page begins with it: one large figure, or a bar and a row of the table for each
branch or good, from the biggest, with the number of days it was worked out from. The hundreds of days
themselves are neither shown nor told to the model, which used to write about those. Until 2026-12-27 a plan
for such a question took the mean of a row, and a chart of 2 million stood beside a text that rightly said 22.

When the question was about something else, the page tells it below the result in words of our own, "An average
day: 1,075,523.26 (over 86 days that have data)" (`average-notes.tsx`), so it is there also when the model's
text is withheld. Sums of two columns are told apart by their names. More than ten of them are read in the
table. What a day adds up to in prices is told to nobody.

### The average receipt

"How did my average receipt change?" was answered with "from 1 008 to 1 998": the best model had taken the
mean of the column "Chek", and that holds the numbers of the receipts. The mean of the sales is not it either
where a receipt has several goods, each in a row of its own. The average receipt is what was sold divided by
the number of receipts, as [on the desk](dashboard.md#how-it-is-made). For such a question `receipts.py` puts
that into the plan, whole, by month or by branch, the best first; the verifier divides once more on its own.
The same for the goods and the profit on a receipt. The line above the answer says what was divided by what.

Whether a column holds the numbers of receipts its name tells ("Chek", "Чек №", "Order ID", "Kassa cheki";
not "Order status", not "Заказчик", and not "Orders" in a list of customers), or the owner on the desk. The
model is told what such a column is (`receipts.ABOUT`), and a plan that adds its numbers up or averages them
is refused. In a file without one a row is a sale, and the average sale is the mean of the rows.

### Profit

No operation of the engine takes one column from another. Asked for "the three goods with the most profit", a
model therefore ranked them by sales and called the sales profit: a wrong answer with right arithmetic. So a
file that tells what the goods cost the shop gets one more column for questions, the last one, named after
what it is made of: "Foyda (Summa − Tannarxi × Soni)" (`analysis/sheet.py`). It is
[the desk's own profit](dashboard.md#how-it-is-made), worked out while the rows are read and written nowhere,
and it is there under the same conditions: one column of costs, money of sales, and costs that can be true.
The line above the answer shows the name, and so the sum behind it.

The name alone was not enough: "Which products were sold at a loss?" got a list of everything that was sold,
and the same question in Uzbek and Russian was refused, "the profit is not worked out". So the model is told
beside the column what it is and how a loss is found (`profit.ABOUT`), and a plan that still forgets it
[is mended](#what-is-mended-in-a-plan). After that, 13 of 13 plans in three languages read the profit, and
six whole answers had the numbers that plain code gives. The remark is there only for a table with a profit.

A test holds the assistant's profit of each good to the desk's and to one added up by hand
(`test_dashboard_units.py`, `test_profit_questions.py`). A sale without a known cost is in neither, and both say how many there are. A
share of a whole is neither shown nor told to the model where one of the groups made a loss: "its share of the
profit is -0.7%" tells nothing.

### Numbers in an answer

Every number in the model's words is looked for in the results, in the question and in what the model was
told of the table, which is its name and how many rows it has (`analyst/narrative.py`).
One that is not there, or that cannot be read, withholds the whole text. How a number is read:

| In the text | Read as |
| --- | --- |
| `76,163`, `76 163`, `76.163` (also with a space that does not break the line), `1 586,73` | the number; it may be rounded by up to 0.5 % |
| "8 mln", "48,3 ming", "624 тысячи", "12k" | together with its word. It may be rounded to its last written digit, by 2.5 % at most: "8 mln" is said of 8 042 500, never of 8 500 000 |
| "8 mln 42 ming 500" | one number |
| "12 %", "12 foiz", "12 процентов" | a percent, for 12.34 or 0.1234 in the results |
| "24.12.2026", "24.12", "12.2026" | a date. It has to be in the results or in the question; the first and the last day of a month that is there are known too |
| "13,860 higher" | a difference of 13 860 or of -13 860 |
| whole numbers up to 20 and the years 1900 to 2100, without a word like "ming" or a percent sign | not checked: "top 3", "in 2026" |

**A word too many is left out.** Now and then a model writes "6 660 000 минг сўм" (thousand) for
6 660 000. When no result is that number of thousands, and the number as it is written (1,000 or more)
is exactly a result or its rounding, the word goes and the text is shown (`narrative.in_full`). Nothing
is changed when a name, a value or the question says that the table is kept in thousands ("Summa, ming
so'm", "тыс. руб.", "$K"): there the word may be right, and the text is withheld as before.

**The text is put into the reader's own writing** (`fmt.sentence`), the sentences of a plan too: `534380000`
becomes `534 380 000`, `2026-10-01 dan` becomes "2026-yil 1-oktabrdan", and a word begun in one alphabet and
ended in the other (`эsa`) is written in one. Names of the table stay as they are: "Cola 1.5 l" is a name. In
Uzbek with Cyrillic letters only the numbers are changed. The numbers are written anew before the check, so
what is checked is what will be read. A number is written anew as a whole or not at all, and `5.367` stays,
because it has two meanings. Until this was so, a right average, `22 277 083.333`, was shown as
`22 277 83,33`. A test now writes numbers in hundreds of ways, and a right one has to stay right.

A good whose name ends in a number is read apart from the amount behind it: "Choy 95 100 000" is 100 000 for
"Choy 95", and not 95 100 000.

### Zero or no data

A step whose filters match no row returns `empty: true` (the engine's `rows_used` is 0) and the
screen says that no data matched; the explanation prompt is told the same. A column with no values
is `no_data` before anything is calculated.

### Languages

The planning prompt lists the common Uzbek terms (jami, o'rtacha, eng ko'p, bo'yicha, oy, takroriy,
bog'liqlik, ...). **Our server tells the model which language to write in**: Uzbek in Latin or in Cyrillic
letters, Russian or English. Left to itself a good model answered a Russian question in Uzbek, because the
columns around it had Uzbek names. `analyst/language.py` tells the language by the words that questions are
made of ("qancha", "сколько", "how much"), also when "қанча" is typed as "канча" on a Russian keyboard. Of
6,000 ordinary sentences it took three in a thousand or fewer for another language. A question too short to
tell ("Samsung?") is answered in the language of the questions before it. If there are none ("top 5"),
nothing is named and the model decides.

The tests check what is sent and what the server does with the answer. How well a model reads a question is
measured by the exams. In the second, with the words of shop owners, the model that the site at home asks
first passed 33 of 35 questions in each of Uzbek, Uzbek in Cyrillic letters and Russian
([results](ml-lab.md#how-far-it-is)).

## Verification (Phase 16)

After the engine runs a step, a separate verifier checks the stored run again from the file
([verification.md](verification.md)). The status is shown per step and for the answer. Steps that
`failed` are not sent to the model and no explanation is written (`explanation_state: "blocked"`).
The model is not told how a result was checked and may not write about it: the page shows it. Told of it,
a model said of verified results that nobody had checked them.

## Domain guidance (Phase 17)

Before planning, the question is looked up in the [knowledge base](knowledge-base.md). Up to three
reviewed excerpts are added to both prompts as a quoted `guidance` block (data, never instructions,
never numbers). If nothing fits there is no such block. The explanation may return `domain_notes`, each citing an excerpt by label; the
server keeps a note only if the label was real and it holds no number that is in neither the excerpt
nor the results. The answer stores `knowledge` (state, available, used) and shows the notes under
"Domain guidance", apart from the AI's own interpretation. A failing or empty knowledge base never
stops an answer. Switch it off with `KNOWLEDGE_ENABLED=false`.
