# Decisions and recommendations

At the end of every phase: name 2-3 improvements or opportunities, weigh user value, technical
complexity and business potential, list the weaknesses of what was built, and say what to do
now, later or never. Update the [vision](PRODUCT_VISION.md) and [roadmap](PRODUCT_ROADMAP.md)
when that is justified. Nothing from a future phase is built without the owner's approval.

Status: **proposed** (waits for the owner), **approved**, **done**, **rejected**. A
recommendation to reject stays proposed until the owner agrees.

## 2026-12-28, several files in one, and why sales changed

The owner was told two things that an analyst does and the site did not: put separate files together, and
name reasons that are not in the file. They asked for both. They also said what this is: a site for data
analytics, not a rival of a shop program such as BILLZ. It is compared with Excel, Power BI, ChatGPT and Julius.

Decisions:

- **[Combining](combining.md) shows before it saves.** The site chooses rows or columns, and says what it joined by
  meaning, which rows are in two files and which names were not found. The old files stay.
- **A look-up never makes more rows.** In Excel and SQL a list that names a thing twice doubles its sales in
  silence. Here such a name gets nothing and is named.
- **[Why it changed](dashboard.md#why-it-changed) is arithmetic.** The parts add up to the change. No model guesses.
- **Reasons outside the file are only set beside it.** The calendar and the owner's notes, with what a day sold then
  and otherwise. The page says that this proves no cause, because it does not.
- No weather, news or prices of others: each needs an outside service, and would sound like a reason by chance.

| Weakness | Consequence | Recommendation | Status |
| --- | --- | --- | --- |
| Both tried on invented files only | Real names are spelt in more ways than was thought of | The files of the first owners | First of all, proposed |
| Names must be the same but for capitals, spaces and apostrophes | "Coca-Cola 1L" does not find "Coca Cola 1 l" | The second idea below | proposed |
| The dates of the hayits end with 2027, and those of 2027 can move by a day | From 2028 Ramazon and the hayits are not shown | One line in `calendar.py` each year | Later, small, proposed |
| The report did not have the reasons | They were read on the desk only | The first idea below | done |

| Idea | User value | Complexity | Business potential | Recommendation | Status |
| --- | --- | --- | --- | --- | --- |
| "Why it changed" with the notes in the report (page, PDF, Excel) | High: what a boss asks first | Middle: the parts are there | An analyst can send it as it is | Next | done |
| "Did you mean?" for names that nearly match when a list is added | High for real files | Middle; the person must confirm each | Fewer empty costs, so more profits shown | Next | proposed |
| Next month's file added to the same combined file with one press | High every month | Middle | A reason to come back | Later | proposed |
| AI that names the cause of a fall | It would look clever | Low | It would invent reasons | Reject | proposed |

### The reasons in reports (2026-12-28)

The explanation is in every sales report, when all behind it was verified: [reports](reports.md#why-the-sales-changed).

| Weakness | Consequence | Recommendation | Status |
| --- | --- | --- | --- |
| A report of the whole file compared only its last weeks | "Why did sales grow?" could be read as about all of it | The first idea below | done |
| It is long: several lists before the charts | A boss may stop before the end | The second idea below, done; the lists stay | partly done |

| Idea | User value | Complexity | Business potential | Recommendation | Status |
| --- | --- | --- | --- | --- | --- |
| For a whole file, compare month with month and say so in the title | High with files of several months | Small to middle | A monthly report worth sending on | Next | done |
| One sentence above the lists: what moved the sales most | High for owners | Small; a fixed rule, no AI | Read on a phone in a minute | Next | done |
| Sending the report to the owner's Telegram each week | High | Middle; needs next week's file | A reason to come back | Later | proposed |

What sets the site apart (the code calculates and a second way checks it, an answer without a question, three
languages, no invented values) is there today, and is tested. That people want it is not proven: it takes 5 to 10
of them with their own files.

## 2026-12-27, empty cells, and whether anybody wants this

The owner asked whether the site also cleans null values as an analyst does, and if not, to add it. It could
fill a column with an average, a middle value or a typed one, step by step. An analyst first asks what the file
itself knows. Now the site does so too ([how, and measured](cleaning.md)).

Decisions:

- **Put back what is proven, ask about the rest.** The missing sum of a sale is its price by its pieces; the
  missing kind of a good stands in the good's other rows. Rows that are complete must prove the rule first.
- **An empty cell may stay empty, and that is the advice.** An average written into a missing sale is an
  invented sale, and it goes into the total. The page offers it and says that it is a guess.
- **Still a copy, still shown before it is saved.** One press mends everything that has one right answer.
- The first look at the empty cells is the same call without a step, so nothing new was needed in the API.

| Weakness | Consequence | Recommendation | Status |
| --- | --- | --- | --- |
| Tried on invented files only | Real ones may break the rules in ways not thought of | The files of the first owners | First of all, proposed |
| A sale with a discount that has no sum gets the sum without it, when discounts are rarer than 2 in 100 | One number is a little too high | Leave the rule out when a column of discounts exists | Next, small, proposed |
| Whoever never opens the page does not learn that cells can be put back | The desk counts without them and says so, no more | The first idea below | proposed |

| Idea | User value | Complexity | Business potential | Recommendation | Status |
| --- | --- | --- | --- | --- | --- |
| The desk says "12 sums can be put back" with one press beside it | High: owners look at the desk only | Low: the calculation is there | Trust on the first day | Next | proposed |
| The same cleaning again for next month's file | High for a monthly export | Middle | A reason to come back | Later | proposed |
| AI that guesses the missing values | It would look clever | Low | It would invent sales | Reject | proposed |

### The market, looked up on the same day

Read in search results, not in the full reports. **Nobody outside has used or paid for this site, so its own
demand is unproven.**

- For it: 92,434 retail enterprises on 1 September 2026, retail turnover up 18.8% in real terms in January to
  August ([statistics](https://stat.uz/img/news/ichki-savdo-08_2026-en_p68088.pdf)). Cash registers are an
  [obligation](https://zamin.uz/en/uzbekistan/180179-tax-committee-reminds-of-fines-for-trading-without-a-cash-register.html),
  so shops have data. A bank agreed to pay
  [up to 12 million dollars](https://thefintechtimes.com/tbc-bank-group-solidifies-presence-in-uzbekistan-with-billz-acquistion)
  for the majority of BILLZ, a shop program with
  [over 5,000 shops](https://digitalbusiness.kz/en/2025-10-09/invested-200-000-of-personal-funds-how-a-startup-from-uzbekistan-secured-12-million-from-a-large-bank/):
  shops here do pay for software.
- Against it: such programs have reports of their own. General AI reads Excel files for nothing or for about 20
  dollars a month. [7.2%](https://kun.uz/en/news/2026/06/01/kazakhstan-leads-central-asia-in-ai-adoption-as-uzbekistan-struggles-with-low-usage-rates-0fddc4)
  of the people aged 15 to 64 used generative AI in the first quarter of 2026.
- So: a tool beside the till for shops that have an export or an Excel file and no analyst, not a second till.
  The next step is ten owners with their own files, and the question whether they would pay. More features
  before that are guesses.

## 2026-12-27, a new site: one desk, glass, Russian, and AI switched on

The owner asked for all of this in one message, for one night, and agreed to everything beforehand: "shop
owners do not understand how the site is built". They kept the right not to like it, so the old site stays
([how to go back](../README.md#always-on-on-this-computer)). The work is on the branch `yangi-dizayn`; the
tag `eski-sayt` is the site before it. Nothing is published, and nothing was bought.

Decisions:

- **The first thing is an answer, not a tool.** A file is told in sentences and a few large figures as soon
  as it is there ([the desk](dashboard.md)). Five places in the menu are for everybody; the tools of an
  analyst are one press further and complete.
- **The desk needs no AI.** Fixed rules read numbers that were calculated and checked. So it costs nothing,
  works for everybody, and cannot invent.
- **It says what costs money first**: goods sold at a loss, goods that stopped selling. A chart shows such
  things only to somebody who looks for them.
- **Glass that a cheap phone can draw.** The background picture is blurred beforehand, so a pane is only a
  translucent colour. Real blur stays in the two bars that lie over moving text.
- **Uzbek, Russian and English say the same**, with one word for one thing in each
  ([the words](i18n.md#the-words-of-the-site)). A text that is missing in one of them fails a test.
- **AI is on for the owner's own site, with their free Google key.** This changes the rule that no file or
  question goes to Google's free service, by the owner's order and for this computer only. The page says who
  gets what; rows are never sent. With `APP_ENV=production` the API still refuses that service.
- **Several models stand in line, the best one first** ([ai.md](ai.md#several-models-one-after-another)). In
  the exam of 105 questions Gemini 3.5 Flash-Lite got 99 right, Gemma 4 31B 95 and Gemma 4 26B 78
  ([details](ml-lab.md#how-far-it-is)). None of them was trained by us.
- **A month is set beside the month before only when the file has all of it.** Half a month compared with a
  whole one always looks like growth.
- **Removed**: preferences for notices that were never sent, the feed of the last actions on the first page,
  and the rows of numbered steps. The database was only added to, so the old site works with it.
- **Going back was tried, not only promised.** The old site started, and failed on what the new one had
  written: one report in Russian stopped the whole list of reports, and a person with Russian got errors. One
  commit on the branch `eski-sayt-tuzatish` mends that, and the saved server has it. Now the old site opens
  the files, reports, charts and conversations of the new one. Russian becomes Uzbek there, one or two
  sentences of a new report stand only in its PDF and Excel file, and there is no AI.
- A file's [profile](performance.md#the-profile-is-made-by-itself) is made by itself. Until today a report
  left out repeated rows, and the assistant knew little about a table, unless somebody had opened the page
  about its quality.
- **A book kept by hand is read as its owner means it** ([the rules](reading-files.md#what-is-understood)). A
  few words among the prices ("kelishilgan") used to leave a file without any money at all; now only those
  rows are left out, and the desk says how many. A date written once a day counts for the whole day, `2 ta`
  is two, and "Non" and "non" are one kind of bread. Nothing is changed in the file, and each of these is
  told.
- **A table with its days side by side is read by its rows** ([the rules](reading-files.md#days-side-by-side)).
  A row for each good and a column for each day is how many people keep their sales, and the owner's own file
  is such a one. Until now it had no answer, or a wrong one: the prices of the goods were added up as if they
  were sales. The sheet is written out once more, a row for each good's day, and the file stays as it is. What
  the numbers under the days are is proven by the file's own totals; if nothing proves it, the desk asks.
- **What the file does not know is not said.** Such a row is not a sale, so there is no number of sales and no
  average sale. A file by months gets no weekdays and no average day, and a list without prices is told in
  pieces.
- **A stored calculation belongs to the rules that read the file, too.** A report used results from its history
  again whenever the engine was the same. After a change in how files are read, the same sheet may hold other
  numbers, so both versions now have to match.
- **Everything begins with the same sheet.** The desk, a report, a new chart and a question used to choose for
  themselves, and the last two took the first sheet, which may be a price list.
- **A correction is made once.** A column that the owner put right on the desk was forgotten by the next visit,
  and neither the reports nor the assistant heard of it. Now it is kept with the file, and all of them go by it
  ([how](dashboard.md#how-it-is-made)). Asked about are only the columns that the site is not sure of. What is
  changed in the form of a report stays with that report.
- **A cut connection does not lose a file.** The page sends it again by itself, up to three times, before it
  asks anybody ([why](production-testing.md)). Shops are on the internet of a phone.
- **What a model writes is put into the reader's own numbers**: `534380000` becomes `534 380 000`, and a week
  is told by its days. What is checked is the text as it will be read. On the last day an answer of the real
  model showed why: its average was right, and our own rewriting lost a digit of it after the check
  ([more](analyst.md#numbers-in-an-answer)).
- **A question about profit gets the profit.** Tried on the last evening: asked for the goods with the most
  profit, the best model ranked them by sales and called the sales profit; asked for goods sold at a loss, it
  listed everything that was sold. Now the profit that the desk works out is a column that a plan can use, the
  model is told what it is, and our server corrects a plan that forgets it ([how](analyst.md#profit)).
- **An average is that of what was asked.** The same evening of trying found two more answers whose arithmetic
  was right and whose meaning was not. "Average monthly sales" showed the average of one row, and "the average
  receipt" the average of the receipts' numbers. Both have one meaning, so our server puts it into the plan:
  the sum of each month, averaged ([how](analyst.md#an-average-day)), and the sales divided by the number of
  receipts ([how](analyst.md#the-average-receipt)). The desk counted receipts by "Order status" too, and does
  not any more.

| Weakness | Consequence | Recommendation | Status |
| --- | --- | --- | --- |
| No shop owner has seen the new site, and the rules were tried on invented shops | What we find simple may not be simple | Two or three owners with files of their own, watched for ten minutes each | First of all, proposed |
| The model is not told what stands in a column. Asked for telephones sold on credit, all three models counted all goods | A wrong number that looks right: 3 of the 105 answers of the best model. The line above it says what was counted | The first idea below | Next, proposed |
| The free service is busy at times, has a daily allowance, and may read what is sent | An answer can take half a minute or not come; not for other people's files | A paid host with a no-training agreement before anybody else uses AI | Before a beta, proposed |
| The desk of a very large file takes time (200,000 rows: about half a minute, shown in parts) | A big shop waits at the first look | Keep the answers of a file after the first time | When such a file comes, later |
| Each file is a world of its own: December's cannot be added to November's | Somebody who exports each month sees no year | The third idea below | After the first owners, proposed |
| Profit needs one clean column of costs. A few words in it ("bilmayman"), or two such columns, and there is none | The desk says nothing of profit, and the assistant asks back | The rule for words among prices, used for costs as well | Next, small, proposed |
| Some tables with days side by side are still not read: two columns under each day, or rows "Kirim, Chiqim, Qoldiq" for each good | No amount, and the person has to rearrange the table | Learn them from real files, one kind at a time | With the first owners' files, proposed |
| A table of indicators by months (a bank's loans, deposits, clients) has no sum, so its desk has little to say | A bank employee sees a count of rows | Choose one indicator, and the desk tells its months | After that, proposed |
| "Non" and "NON" are counted as one, but stay two spellings in the file | Another program that reads the cleaned file sees two goods | One press in cleaning: write the same names in the same way | Later, proposed |
| The pages were looked at by eye, and the browser tests run no scripts | A mistake in a press or a drag shows late | Tests that drive a real browser (a new dependency) | Later, needs a yes |

| Idea | User value | Complexity | Business potential | Recommendation | Status |
| --- | --- | --- | --- | --- | --- |
| A word of the question that the table has and the plan forgot: "You said “telefon”. Only telephones?" | High: it catches the one kind of mistake that all models make | Middle: names are looked for already; ordinary words have to stay out | Trust, without a better model | Next | proposed |
| Send the file to the Telegram bot, and get the desk back there: the figures, what matters, the PDF | Probably high: people sign in with that bot already, and there would be no site to learn. To be asked of the first owners | Middle: the bot and the accounts are there; it needs a queue and a limit | A file passed on in a chat is how others would hear of us | After the first owners have used the site | proposed |
| Add a new file to an old one, so that the months become one history | High for who exports every month | Middle to high: columns have to match, and rows must not be counted twice | A reason to come back every month, which is what a subscription is paid for | After that | proposed |

To reject: **a board on which people place charts themselves**. Analysts have other tools for it, shop owners
will not build one, and it would bring back the site that they did not understand. Proposed.

## 2026-12-27, what was counted, above each number

The owner said yes to the first idea of [2026-12-26](#2026-12-26-three-errors-that-the-second-exam-showed).
Above each result of an AI answer one line now says what was counted, and what was not narrowed
([how](analyst.md#what-was-counted)):

> Calculated: sum of Дона · Тўлов: only “Бўлиб тўлаш” · Товар and Сана: all

AI stays off on the site, so nobody sees the line yet.

Decisions:

- **Our server writes it from what the engine is asked, not the model.** A model that misreads a question
  gives its result a wrong title and a wrong explanation as well.
- **What has no condition is named.** The mistake of the exam was a condition that was missing, and nobody
  notices what is not there.
- **The note "every number was calculated a second time" now sends the person to the line.** That check
  confirms the arithmetic only, and "verified" may be taken for more than it is.
- Columns and names are written as the table has them: people know their own table.
- On the exam's own plans the line shows the mistake in six of the seven answers of Gemma 4 26B that were
  wrong and looked right, and in both of 31B's so far ([which](ml-lab.md#what-the-exam-changed)).

| Weakness | Consequence | Recommendation | Status |
| --- | --- | --- | --- |
| The line has to be read. Nothing notices a missing condition by itself, and nobody has tried whether shop owners read it | A person in a hurry takes the wrong number | The second idea below, and a look at how two or three owners read an answer | Before AI is switched on for others, proposed |
| Older than this change, seen while looking at the page: "Show the numbers" speaks our engine's language, "totals", "fn", "column 5", in English on the Uzbek page too. The analysis history shows bare JSON | When the explanation is withheld or cannot be read, that table is the whole answer, and a shop owner cannot read it either | The first idea below | **Done** 2026-12-27 |
| The columns that people ask by are known by their names. One with an unusual name is not mentioned when it has no condition | The line says nothing where it should warn | More words, when real tables show them | With the files of shop owners, later |
| A table with many such columns makes the line long | It is read less | Eight are named at most, the goods and the time first | - |

| Idea | User value | Complexity | Business potential | Recommendation | Status |
| --- | --- | --- | --- | --- | --- |
| The numbers of a result in plain words: the names of the columns, "total", "share", amounts as people write them; the same on the page of the history | High: everybody who opens an answer sees them. Ten of the 105 answers of Gemma 4 26B were right numbers without words | Low to middle: nine kinds of result, no AI | An answer that can be read without AI's words | Next, before AI is switched on for anybody | **Done** 2026-12-27, [above](#2026-12-27-a-new-site-one-desk-glass-russian-and-ai-switched-on) |
| A word of the question that the table has and the plan forgot: "You said “telefon”. Only telephones?" | High: four of the seven wrong answers had such a word, and the person need not notice anything | Middle: names are looked for already; ordinary words of a question have to stay out | Fewer wrong numbers, without a better model | After that, before AI is switched on for others | proposed |
| A condition that is changed by pressing it: "Товар: all" becomes "Телефон", and it is counted again without AI | High: a wrong plan is mended in a second, at no cost | Middle to high | What a chat alone cannot do | When people use the answers | proposed |

To reject: **a second model that checks the plan of the first**. Each question would cost twice as much,
and with the telephones both models of the exam made the same mistake. Proposed.

## 2026-12-26, an average day in the report

The owner said yes to the second idea of the section below. The sales report now says what an average day
brings ([how](reports.md#an-average-day)), on the page, in the PDF and in the Excel file. It needs no AI,
so everybody has it now.

Decisions:

- **The number has a section of its own**, so it is counted a second time and carries a status, like every
  other number of the report. The key finding rests on that section.
- **The report says over how many days it is.** A day without a sale is not counted, because the table
  cannot tell a closed shop from a bad day.
- **Nothing is said when the file does not tell days.** With one row for each month, "an average day brings
  30 million" would be a month's sales: right arithmetic, and a wrong answer that looks right.
- Reports made before stay as they are: a finished report is never changed.

| Weakness | Consequence | Recommendation | Status |
| --- | --- | --- | --- |
| A file that has monthly totals for one year and single sales for the next | A month is counted as one day, and the average is too high | Leave out the part with one row for each month | When a real file shows it, later |
| One more calculation in each report | Not felt with a shop's file. About 7 seconds more for the biggest file we take (50 MiB, 985,000 rows), whose report took 47 | Accept | - |

## 2026-12-26, three errors that the second exam showed

The owner said yes to mending them before AI is switched on. All three are changed, each with tests that
fail without the change. The exam goes on with the product as it was, and
[30 new questions](ml-lab.md#what-the-exam-changed) try it as it is now: Gemma 4 26B found the right
number for 27 of them, and 31B for the five that it has got to. AI stays off on the site.

Decisions:

- **The engine gives [an average day](analyst.md#an-average-day)**, week and month next to the sums, and
  the check counts it again in its own way. The model has nothing left to divide. A day without a sale is
  not among the days that are counted, because the table cannot tell a closed shop from a bad day; the
  page says over how many days it is.
- **The page tells the average in words of its own.** The number that was asked for must not depend on
  whether a model's text can be shown.
- **A comparison of two months finds its dates by itself** when the table has one column of dates
  ([the rule](analyst.md#what-is-mended-in-a-plan)). With two of them (sold on, paid on) nothing is
  taken: the wrong one gives a number that looks right.
- **A word too many behind a number is left out** ([when](analyst.md#numbers-in-an-answer)), and only when
  the number without it is exactly a result. The number itself is never touched.
- The independent check marked a right result as failed when a name in it was longer than 200 letters.
  Found on the way and corrected.

| Weakness | Consequence | Recommendation | Status |
| --- | --- | --- | --- |
| Our checks see the arithmetic, not whether the question was understood. Asked for telephones sold on credit, the smaller model counted all goods sold on credit | A wrong number that looks right: 7 of 105 answers of Gemma 4 26B, 1 of the first 49 of 31B | The first idea below | The person can see it since 2026-12-27, [above](#2026-12-27-what-was-counted-above-each-number); nothing notices it by itself |
| A model that its host does not hold to a shape wraps its words in the description of that shape: Gemma 4 26B in 8 of 85 explanations of the exam, and in 14 of 28 of the new questions | The numbers without words | Read the words out of the wrapping | Small; only if a smaller model or a host without forced shapes is chosen, proposed |
| A table kept in thousands: "6 660 thousand" is right there, and is still withheld | The number without words | Tell the check in what a column is kept | When a real table shows it, later |
| A comparison that forgets what to add up stays without an answer (2 of 25 such plans, both of the smaller model) | "No result", and the person asks again | Nothing is taken: money or the number of sales would be a guess | Later |
| A model may name a currency that the table does not have (seen once, "tenge") | A wrong word next to a right number | The check looks for names of currencies too | Small, before AI is switched on for others, proposed |
| With the default setting a table wider than about 88 columns cannot be asked about; it was 99 before the instructions grew | The question is refused before any cost | Send only the columns that the question may need | When a real table shows it, later |

| Idea | User value | Complexity | Business potential | Recommendation | Status |
| --- | --- | --- | --- | --- | --- |
| What was counted, in one line above each number: "only: nasiya; all goods; 1 to 31 December" | High: the owner of the shop sees at once that telephones were asked for and all goods were counted | Low: the plan has it, and no model is asked | Trust, which is what we sell | Next, before AI is switched on for others | **Done** 2026-12-27, [above](#2026-12-27-what-was-counted-above-each-number) |
| The average day in the key findings of a report | High: it is what a shop owner asks first, and it needs no AI | Low: the engine has it now | Every user sees it, at no cost | Next, small | **Done** 2026-12-26, [above](#2026-12-26-an-average-day-in-the-report) |

To reject: **Gemma 4 26B in place of 31B**, though it answers faster and its free host is less busy. It got
78 of 105 right, 31B 45 of its first 49, and a wrong number costs more than a slow one. Proposed.

## 2026-12-26, three small errors

The owner said yes to the three errors that were found on the way and are told in the sections below.
All three are fixed, each with a test that fails without the fix.

Decisions:

- **A time with its zone is told in Tashkent time**, not in the time it is written in. A web shop saves a
  sale at one in the morning of 1 November as `2026-10-31T20:00:00Z`; its owner counts that sale in
  November. The page and the report say that the times were changed. A day that a program saved as its
  midnight stays that day, whatever the zone.
- **A question waits for its file**, up to 25 seconds, instead of asking the person to come back in a
  moment. A file is read again a day after its last use, so this was no rare case: it met whoever came
  back the next day.
- **A form that failed keeps all that was filled in.** The report form forgot the chosen language the same
  way (on an English page a report asked for in Uzbek came in English at the second try), and the question
  about names forgot the picks. Both were corrected with the first.
- A second deletion of the same account waits for the first and has nothing left to do. It counts as done,
  because what was asked for has happened.
- The reading of files, the profile, the analyses and cleaning got a new version, so each file is read
  again when it is next opened.

| Weakness | Consequence | Recommendation | Status |
| --- | --- | --- | --- |
| A question about a file whose own page was never opened is planned without the file's profile: how many different values a column has, its first and last date. The exams always had it | The model knows less than it did in the exam | The question makes the profile too, now that it waits for the file | Small, before AI is switched on, proposed |
| A file that keeps another zone's time without saying so cannot be told from one in the shop's own time | Sales near midnight may fall on the day before | The page could ask where the file comes from | When a real file shows it, later |

## 2026-12-26, an exam of a shop owner's questions, and goods named in another language

The owner said yes to the second exam and to trying "guruch" for `Рис`. Both are built
([the exam](ml-lab.md#the-exam-of-a-shop-owners-questions), [names](analyst.md#names-in-a-question)):
asked for "guruch" or "choy", the product adds up what the table calls `Рис` and `Чай` as well, and the
answer says so. **The exam is not finished**: the free host is so busy that Gemma 4 31B has answered 49 of
the 105 questions, 45 of them right; the smaller model has answered all, 78 of them right
([how far](ml-lab.md#how-far-it-is)). AI stays off on the site.

Decisions:

- **What a person sees is judged**, not how the model planned it: the right number, said in words, in the
  language and the letters of the question.
- The instructions are tried and changed with a fourth shop, which is not in the exam, and the exam is
  taken once after that. The first measurement stays in the page as it is.
- **The model says what else a thing is called; our server looks for all of these words in the table.** The
  model still sees no names while it plans. A dictionary of our own was not made: goods are endless, and
  the model knows the languages already.
- For a brand or a person there are no other words: "Aziz" and "Aziza" are two people. The answer names the
  one that was left out.
- **A word is a whole word.** "All with наличные" took in "Безналичные", and "choy" would take in
  "choynak". A shop's total must not have strangers in it.
- A plan that waits for the person is kept as the model wrote it, and every name in it is looked for once
  more with the pick. Keeping it half settled gave wrong totals in random tables.
- **A date without a time is the whole day.** "In October" left out the sales of the 31st when the table had
  times. This was wrong in every filter, in charts too, and the independent check could not see it, because
  it shares the reading of filters with the engine.
- The check of numbers in a text reads "8 mln", "48,3 минг", "624 тысячи" together with the word, and dates
  as dates. "8 mln" passed as a harmless 8 before. It knows how many rows the table has: "145 of 330 rows"
  was withheld.
- **"How much was sold" is money**, and where a question may mean goods or money, both are added up. One
  number would be the wrong one half of the time, and a shop owner does not want to be asked back.
- **What our server can tell for certain is not left to the model**: the language of the question, the date
  (Tashkent time), whether a result was checked, whether the table has a name. A model that was left to tell
  these things got them wrong.

### Weaknesses

| Weakness | Consequence | Recommendation | Status |
| --- | --- | --- | --- |
| The other words come from the model, and nobody checks them | A wrong word would take in wrong goods. The answer says what was read as what, and how many names | Count such cases with real questions | When the owner uses it, proposed |
| About one answer in eighty of Gemma 4 31B cannot be read: it repeats a word without end, or the host's own filter stops it | The numbers come without words, or no answer at all | Ask once more | When the owner uses it, proposed |
| The exam was written by the one who builds the product, and no shop owner has read it | Real questions will be put otherwise | The first opportunity below | Next, proposed |
| The engine and the check share the code that reads filters | A mistake there passes as verified, as the last day of the month did | The second opportunity below | Soon, proposed |
| The AI summary of a report has been asked of no real model, and its instructions still have a rule that misled models here (they are told how each result was checked) | It may say of a verified number that nobody checked it | Give it the same change, and an exam of its own | Before reports with AI are switched on, proposed |
| Found on the way, and older than this: an account deleted from two places at the same moment can end in a server error for one of them (the two wait for each other in the database; seen once in many runs) | The account is deleted all the same, and the message is wrong | One at a time, and "already deleted" counts as done | **Done** 2026-12-26, [above](#2026-12-26-three-small-errors) |
| "How much a day on average?" was answered once with the average sale, and nothing could tell, as the arithmetic was right. Our engine has no average day to offer: a model that understands the question has to work it out itself, and such a number is withheld as a rule | A wrong number that looks right, or no words, to a question that every shop asks | The engine gives the average of the days (or weeks, or months) next to their sums | **Done** 2026-12-26, [above](#2026-12-26-three-errors-that-the-second-exam-showed) |
| A plan to compare two months sometimes does not say which column has the dates | No answer to "did sales grow in November?" | When a table has one column of dates, our server takes it | **Done** 2026-12-26, [above](#2026-12-26-three-errors-that-the-second-exam-showed) |
| Gemma 4 31B puts "минг" (thousand) behind a whole number in some Cyrillic answers | The text is withheld, and only the number is shown | When the number without the word is exactly a result, and with it is none, leave the word out | **Done** 2026-12-26, [above](#2026-12-26-three-errors-that-the-second-exam-showed) |
| The day is Tashkent's for everybody | In another country "yesterday" may be a day off | The browser says where it is | When there are users elsewhere, later |

### Opportunities

| Idea | User value | Complexity | Business potential | Recommendation | Status |
| --- | --- | --- | --- | --- | --- |
| Two or three real tables of shops, with permission and without customers' names, and what their owners would ask of them | High: it shows what no invented shop can | Low for us; the owner has to ask people | Shows whether shops would pay for it | Next, before AI is switched on for anybody but the owner | proposed |
| The check reads the conditions of a question by its own code | High: "verified" would mean the choice of rows too, and not only the arithmetic | Medium | The promise the product is sold with | Soon | proposed |
| Dates with a time zone (`2026-10-31T18:40:05Z`), as online shops and bots export them, are read as dates | High for who has such a file: without it there are no months and no trends | Low | Online shops | Now, small | **Done** 2026-12-26, [above](#2026-12-26-three-small-errors) |

### Ideas to reject

| Idea | Why | Status |
| --- | --- | --- |
| Showing the names in the table to the model, so that it picks the right one | A customer's goods, customers and debts would go to a host with every question, and the names of a big shop do not fit | proposed |
| Changing the instructions until the exam is passed | It would measure how well they fit the exam, and nothing else | proposed |

## 2026-12-25, names in a question are looked for in the table

The owner said yes to the first opportunity of [the section below](#2026-12-25-an-open-model-can-be-connected).
A name in a question is now looked for among the names in its column, on our own server. "Online" finds
`online`, "Тошкент" finds `Toshkent`, and the answer says what was read as what. A name that is not there
is asked about: the person sees what the table has and picks
([how it works](analyst.md#names-in-a-question)). The eight questions of the exam that name a value give
the right numbers with both models now, six at once and two after a pick; before, three or four of them
were answered with "no data". AI stays off on the site.

Decisions:

- **A name that is not in the table is never guessed**, however close another one looks, and nothing is
  picked in advance. A wrong name gives a wrong number that looks right.
- The same name in other letters is taken without asking. Questions that everybody answers the same way
  teach people to press without reading.
- Asking goes the way that was there: a plan that waits for the person. The model is not asked again, so a
  pick costs nothing, and the browser sends a position in the stored list, never text.
- "All with this word in the name" comes first where several names have it: who asks about tea seldom means
  one packet. It is kept as the word and not as a list, because a message can hold 64 KB.
- The model still sees none of the names while it plans, and those that were offered are not put into the
  conversation it reads.
- The engine and the verifier compare as before. They get the name as the table writes it. New in the
  engine is only that `contains` takes several words.
- The results of the exam were not changed. What the matching adds is told apart
  ([lab](ml-lab.md#results)).

### Weaknesses

| Weakness | Consequence | Recommendation | Status |
| --- | --- | --- | --- |
| A name in another language is not found: "guruch" for "Рис" | The person is asked, and among ten names of a big shop the right one may not be there | The first opportunity below | **Done** 2026-12-26, [above](#2026-12-26-an-exam-of-a-shop-owners-questions-and-goods-named-in-another-language) |
| "All with this word" takes parts of words too: all with "Чай" has "Чайник" in it | A few other goods in the total | The number of names is shown. Whole words only, when a real file shows the need | **Done** 2026-12-26: "наличные" had "Безналичные" in it |
| A group cannot be left out ("all but Samsung") or compared with another | The person is asked for one name instead | "Does not contain" in the engine, and groups as sides of a comparison | Later, proposed |
| Found on the way, and older than this: when the first question of a conversation comes while the file is still being read, the form asks to try again and has forgotten which file was chosen | The file has to be chosen again | Keep the choice, as the question is kept | **Done** 2026-12-26, [above](#2026-12-26-three-small-errors) |

### Opportunities

| Idea | User value | Complexity | Business potential | Recommendation | Status |
| --- | --- | --- | --- | --- | --- |
| The model writes a name in the languages of our shops ("guruch", "рис", "rice"), and our server takes the one that the table has. The model still sees no names | High if goods are written in one language and asked about in another; real files will show how often | Low to medium. It changes the instructions, so the exam has to be taken again | A local advantage | Together with the second exam | **done** 2026-12-26 |
| A pick is remembered for the rest of the conversation | Medium: nobody wants to answer the same question twice | Low | Longer conversations | Before anyone but the owner uses it | proposed |
| A box to search all the names, when the right one is not among the ten | Medium | Low to medium | None by itself | When real use shows how often it happens | proposed |

### Ideas to reject

| Idea | Why | Status |
| --- | --- | --- |
| Taking the nearest name without asking | When it is the wrong one, the number still looks right and nobody notices | proposed |

## 2026-12-25, an open model can be connected

The owner said yes to connecting an open model, and made a free key for the exam. The product can now
ask one at any host that speaks `/chat/completions` ([settings](ai.md#an-open-model)). Two Gemma models
have answered the 90 cases at Google, free of charge: **Gemma 4 31B got 42 of 45 English and 35 of 45
Uzbek questions right**, Gemma 4 26B 42 and 25 ([results](ml-lab.md#the-exam-at-a-free-host)). AI stays
off on the site.

Decisions:

- **Gemma 4 31B is the model to go on with**, held to the shape of the answer by the host. 26B answers six
  times quicker at the same host, but in Uzbek more than four of its answers in ten were wrong, wordless
  or in English.
- One adapter for all hosts of open models, not one for each. What it does like OpenAI's (waiting, trying
  again, errors, keeping the key out of the log) is written once.
- The exam asks through the product's own adapter, instructions and checks. A model that does well there
  does well in the product, and nothing has to be written twice.
- Google's free service is for the exam only. The product refuses its address, and reads the free key
  under no name.
- The model is shown the shape of its answer in words too. A host may hold it to the shape without telling
  it what the fields are called.
- No temperature is sent to an open model. Its makers name the settings that suit it; at 0, which we ask
  OpenAI for, Gemma 4 26B repeated a word until it was cut off.
- The lists of allowed values in a plan now say their type. Google documents it so, and OpenAI
  [refuses a field without one](https://community.openai.com/t/invalid-schema-for-response-format-schema-must-have-a-type-key/1147207):
  the first real question to OpenAI would probably have failed.
- The exam itself was examined first: a made-up model that plans what each case expects passes 90 of 90.
- The rules of judging changed after the first answers had been seen, and the lab page says how. A result
  is told twice, by the strict rules and as read by a person.
- What the answers showed to be wrong in the product was mended at once
  ([list](ml-lab.md#results)): the check that keeps invented numbers out had a hole.

### Weaknesses

| Weakness | Consequence | Recommendation | Status |
| --- | --- | --- | --- |
| The model is not told which values a text column holds, and a value is compared letter by letter | "Onlayn" or "Online" finds nothing in a table that says `online`, and the answer is that there is no data. 3 of the 8 questions that name a value failed so with the better model | Look for the value on our own server and ask back when it is not there, below | **Done** 2026-12-25, [above](#2026-12-25-names-in-a-question-are-looked-for-in-the-table) |
| The exam asks for one calculation at a time, about four small tables, in today's Latin letters | A good result says little about a shop's own questions, Cyrillic or Russian | A second exam, below | **Done** 2026-12-26, [above](#2026-12-26-an-exam-of-a-shop-owners-questions-and-goods-named-in-another-language) |
| How quick the model is at a host that is paid is not known. At the free one 63 of 159 answers took longer than the 30 seconds the product waits | A person waits a minute, or sees an error | Ask the chosen host a few questions before switching it on | With the paid host, proposed |
| The numbers in an explanation are checked, the words around them are not | "More than 16 times" was said for exactly 16 | The table stays above the words, as now. Count such sentences in the second exam | Later, proposed |
| The page for questions does not say that the question, the column names and the results, with names of customers if the question asks for them, go to a host | A person cannot decide what to ask | One sentence on the page, and a host that keeps nothing | Before anyone but the owner uses it, proposed |

### Opportunities

Those of [the section below](#2026-12-25-shop-files-read-as-people-write-them) stay first; these are new.

| Idea | User value | Complexity | Business potential | Recommendation | Status |
| --- | --- | --- | --- | --- | --- |
| A value in a question is looked for among the values of the column, on our own server: capital letters, apostrophes and alphabets do not matter, and the answer says what was taken for what. If none fits, the person is shown the values that exist and picks one. The model still sees none of them while it plans | High: people write names as they say them | Medium: the letters are already read alike in files | The difference between "no data" and an answer | Before switching AI on | **done** 2026-12-25 |
| Questions ready to press, made from the columns of the file ("Which products bring the most money?") | High: an owner does not know what may be asked | Low: the report already recognises the columns | More questions are asked, and they are ones that work | Together with switching AI on | proposed |
| A second exam: 60 to 100 questions as shop owners ask them, in both Uzbek alphabets and Russian, about tables like theirs. The engine gives the truth | Indirect: shows which model to trust before a customer finds out | Medium, no cost | Also the measure for training | Before anyone but the owner uses it | **done** 2026-12-26 |

Training a model of our own waits for that second exam: what the better model gets wrong in this one is
little, and nearly each mistake is of another kind.

### Ideas to reject

| Idea | Why | Status |
| --- | --- | --- |
| Google's free service for customers' questions, because it costs nothing | People may read them, products learn from them, and its [terms](https://aistudio.google.com/docs/terms) forbid personal data there. It was also too busy to answer in time | proposed |
| Such a model on the owner's own computer | It has 8 GB of memory. The two that fit passed 2 of 90 cases and 0 of 30 | proposed |
| Telling the model the values of the columns, so that it writes them right | They are names of customers, products and cities, and all of them would go to the host with every question. Today only those in a result do | proposed |

## 2026-12-25, shop files read as people write them

The owner said yes to fixing the wrong totals first. The nine weaknesses found
[the day before](#2026-12-24-do-the-numbers-hold-and-an-open-model-of-our-own) are fixed, and with them
the money that gave no answer, titles above a table, and the cleaning suggestion that would have
deleted real sales. How a file is read now, the results, and what is still not understood:
[reading-files.md](reading-files.md). In short: of 38 ways of saving one shop's sales 37 give the right
total (14 before) and none a wrong one (13 before); 5,000 random files gave no wrong total.

Decisions:

- One place understands a file: the index that everything reads. Doing it in the report alone would have
  been quicker, but the table on the page and the report would have disagreed.
- A column is read in one way for all of its cells, or it stays text. Nothing is rounded or filled in.
- A guess is told where the person makes the report, and keeps the report from "verified" until they say
  that it is right. The stored record of the check is not touched.
- The calculated column and the rows left out do not change the file, its size or its checksum. A cleaned
  copy is written by us and taken as it is.
- "Rose" and "fell" need a change of 5 % that chance would make once in fifty cases.
- A new chart starts with the money that a report would take. It used to start with the first column of
  numbers, often a price, and offered its sum.
- Files uploaded before are read by the new rules when they are next opened. Reports made before stay as
  they were made, wrong totals included: a new one has to be made.

### Weaknesses

| Weakness | Consequence | Recommendation | Status |
| --- | --- | --- | --- |
| Every file in these checks was invented | Something ordinary may still be missing | Two or three real files from shop owners, with permission and without customers' names | Now, by the owner |
| One product written in three alphabets is three products | Sales of one product are spread over the ranking | Join them, and show what was joined | Next, proposed |
| Months side by side, names of columns in two rows, no names at all | No answer, and the report says so | See first how often real files are like that | Later, proposed |
| Groups in reports of accounting programs count as sales when the file has no total at the end | Up to twice the sales, and nothing is noticed | Learn from real files of such programs | With the first real file, proposed |
| "Verified" under a single analysis or an answer is still about the arithmetic only; the sentence beside it now says so | A reader may take it for more | Carry the notes to answers as well | Later, proposed |

### Opportunities

| Idea | User value | Complexity | Business potential | Recommendation | Status |
| --- | --- | --- | --- | --- | --- |
| The sales report by itself right after an upload, and profit when the file has a cost column. The columns, the sheet and the cost are recognised now | High: the answer comes before any question | Low to medium | Decides whether people stay after the first minute | Now | proposed |
| One product in three alphabets, joined by a fixed table of letters | High, and higher from April 2027 | Low to medium | A local advantage | Now, small | proposed |
| An open model connected as it is and measured with the 90 cases ([lab](ml-lab.md#an-open-model-of-our-own-proposed-2026-12-24)) | High once it answers well in Uzbek | Medium; needs an account, a key and a yes to spending | High | Next | connected 2026-12-25; the measuring waits for a key |

### Ideas to reject

| Idea | Why | Status |
| --- | --- | --- |
| Letting a language model find the header, the totals and the amount | Rows would leave the site, the answer could change from one time to the next, and nobody could check it. Fixed rules are tested on thousands of files | proposed |
| Taking the likelier of two readings without a word | A wrong total that looks right costs more trust than a question | proposed |

## 2026-12-24, do the numbers hold, and an open model of our own

The owner asked what would put the site ahead of its competitors, whether it really works, and when
open models can be joined to it and trained. The second question was answered by checks on invented
data, each compared with a calculation written separately. Six of the files also went through the
running site with a made-up person, who was removed afterwards. Nothing was built or changed.

| Check | Result |
| --- | --- |
| Arithmetic: 24 clean tables, both ways of calculating, 432 comparisons (sums, means, medians, shares, growth, filters, rankings, correlation, repeated rows) | 0 wrong |
| One shop's 600 sales saved in 38 ways | 6 read completely; 8 with the right total but without the date, the product or the category; 11 without an answer, and the site says so; **13 with a wrong total** |
| Sales of 120 shops in which nothing changed | "Rose" or "fell" for all 120, by 10 % or more for 48 |
| The weakest week of the same shops | An incomplete week for 119 of 120 |
| Four products written in three alphabets | Counted as 11 products |

The 38 ways are a judgement of what shops do; no real shop file was at hand. The scripts are kept
beside the lab, in `C:\dev\dataanalix-lab\file-exam`.

### Weaknesses

| Weakness | Consequence | Recommendation | Status |
| --- | --- | --- | --- |
| The first number column with a known word in its name becomes the sales amount: `Sotuv narxi` before `Jami`, `Savdo raqami` before `Summa`, `Jami soni` before `Jami summa` | Prices, receipt numbers or pieces are added up as sales. The first is an ordinary shop file | Weigh all columns: words for a price, a number or a count speak against it, and amount = price × quantity is checked in the rows | done 2026-12-25 |
| Total and subtotal rows are counted as sales | Twice the sales | Recognise them by name and by sum, set them aside, say so | done 2026-12-25 |
| `52.000` and `52,000` in a text cell are read as 52 | A thousand times less | Three digits after every mark mean thousands; say what was assumed | done 2026-12-25 |
| A workbook with a sheet for each month: the report takes the first and offers no other | One month instead of three | Join sheets with the same columns, or let the person choose | done 2026-12-25 |
| Every one of these reports is marked "verified" | The mark is about the arithmetic; a reader takes it for the whole report | Say what was checked, and hold the mark back while rows or columns are a guess | done 2026-12-25 |
| "Rose" or "fell" compares two single weeks | Chance is told as growth | Compare longer stretches, and say "no clear change" when it is within the usual swings | done 2026-12-25 |
| Dates such as `24/12/2026`, `4.12.2026`, `24.12.26`, `24.12.2026 14:35` and "24 dekabr 2026" stay text | No weeks or months in the report | Read them when the whole column agrees | done 2026-12-25 |
| "Номенклатура" (1C) and the Uzbek names in Cyrillic are not known | No products in the report | Add them, and the same names in the new letters | done 2026-12-25 |
| A CSV saved by a Russian-language Excel (Windows-1251), or starting with `sep=;`, is refused | The most ordinary "Save as CSV" does not open | Recognise both | done 2026-12-25 |

### Opportunities

Those of [the look through a shop owner's eyes](#2026-12-24-through-a-shop-owners-eyes) stay; these
are new.

| Idea | User value | Complexity | Business potential | Recommendation | Status |
| --- | --- | --- | --- | --- | --- |
| One product in three alphabets: Shakar, Шакар and Şakar are one. The [new Uzbek alphabet](https://lex.uz/uz/docs/8549958) (ö, ğ, ş, ç) takes effect on 2027-04-22, and files will [mix spellings for years](https://www.spot.uz/ru/2026/12/16/new-uzb/) | High, and higher from April | Low to medium: a fixed table of letters; the person sees what is joined | A local advantage | Now, with the files | proposed |
| Send the file to the Telegram bot, get the report back there | High: no new place to learn | Medium: files through the bot, consent, limits; the bot exists | High: BILLZ's bot reports what its own tills recorded | Next, after the files | proposed |
| Touch a number, see the rows it came from | High: a chat assistant cannot promise that | Medium | Trust | Next | proposed |
| An open model for questions in Uzbek, later [trained on our own checked examples](ml-lab.md#an-open-model-of-our-own-proposed-2026-12-24) | High once the numbers are right | Medium to connect, high to train | High | Connect and measure after the files; train after the measurement | proposed |
| A photo of a notebook page becomes a table that the owner corrects | Possibly high: those who have no file | High: reading handwriting has to be measured first | Opens the larger group | Later, with an open model that sees | proposed |

### Ideas to reject

| Idea | Why | Status |
| --- | --- | --- |
| A model trained from nothing, or a model that calculates | The first costs far more than adapting one; the second gives guesses where the engine gives numbers | proposed |
| A rented GPU server now | It costs money every hour, used or not; hosts of open models charge by use | proposed |

## 2026-12-24, through a shop owner's eyes

The owner asked what the site lacks, what to work on next and whether it can succeed. Publishing was
answered with "not now". A made-up shop owner then tried the site at home: AI off, Uzbek, a
phone-sized screen, and the same 2,029 invented sales (135,829,000 so'm) saved in three ways. The
account and its files were removed afterwards. No real shop file was at hand, so the three are a
judgement of what shops export. Nothing was built.

| File | What happened |
| --- | --- |
| Export of a till program: Russian column names, plain numbers (XLSX) | The sales report found the columns itself. Total, products, weeks and branches were right |
| CSV saved by Excel with local settings, money as `13 000,00` | Money is read as text. A chart does not offer it, and the report leaves the sales amount empty and refuses it when chosen by hand. Converting the columns in Cleaning works, but nothing says so |
| Report of an accounting program: title, period, empty row, table, total row (XLSX) | The title is taken for the column names, so there is no report. A chart counts the total row as one more product, which doubles the sum |

### Opportunities

| Idea | User value | Complexity | Business potential | Recommendation | Status |
| --- | --- | --- | --- | --- | --- |
| Read local files as they are: money with spaces and commas, column names below a title, total rows set aside, and say what was assumed | High: two of the three files give no answer today | Medium: Cleaning already reads such numbers; finding the row of names is new | Needed for any shop | Now, first | done 2026-12-25 |
| The sales report by itself after an upload, and on the home page | High: today a table and statistics come first, and home counts projects and files, not sales | Medium: the report exists | Decides whether people stay after the first minute | Now, after the files | proposed |
| Profit when the file has a cost column | High: the report ignores the column today | Low to medium | High | Now, with the report | proposed |
| Real files from about five shop owners, with permission and without customers' names, and a look at what they do with the report | High: shows what breaks, and whether anyone would come back or pay | None: no code | Tests the market before more is built | Now, by the owner | proposed |
| The report in Telegram every week, through the bot that exists | High: a reason to come back | Medium: a schedule, consent, and a site that is always on | A local competitor already does it | Next | proposed |
| Russian as a third language; until then Uzbek, not English, for a phone set to Russian | Medium | The second part is one line; the first is every text | More people can use it | The line now, the language later | proposed |

### Weaknesses

| Weakness | Consequence | Recommendation | Status |
| --- | --- | --- | --- |
| The report calls an incomplete first week the weakest and marks it verified (4 days and 7.7 million; the weakest full week was 2026-W50 with 8.2 million) | A wrong conclusion from right numbers | Leave incomplete first and last periods out, as the trend already does | done 2026-12-25 |
| Cleaning's only suggestion for the CSV was to remove 93 repeated rows, which were separate sales | 6.2 million of sales (4.6 %) would disappear | Suggest it only when a column numbers the sales; otherwise explain | done 2026-12-25 |
| "AI analyst" stands in the menu while AI is off, and no real model was ever tried | The name promises what the site cannot do | Hide it while AI is off; one small paid check before real users | proposed |
| "Toifa" is not known as a category and "To'lov turi" (way of paying) is taken for one; weeks read `2026-W48` | The report looks foreign to a shop owner | Add the words; write the dates of the week | words done 2026-12-25; weeks proposed |
| On a phone the text of the "AI usage" card is wider than the card, and the report form shows the same error twice | Looks careless | With the report | proposed |

### The market

An opinion with sources, not a proof.

- As it is, it would not take off. A shop with a till program does not need it:
  [BILLZ](https://billz.io/) sends sales, cash and top products to the manager by Telegram, from
  [99,000 so'm a month](https://billz.io/prices). Whoever likes AI can give ChatGPT
  [three files a day for free](https://help.openai.com/en/articles/8555545-file-uploads-faq).
- There may be room beside them: owners who keep sales in Excel or 1C and have nobody to analyse
  them. BILLZ's founders say 80 % of shops use
  [notebooks or Excel](https://digitalbusiness.kz/2026-03-01/parni-iz-uzbekistana-potratili-200-tisyach-chtobi-pobedit-excel/);
  those with a notebook have no file to upload. This is the proposed first target user.
- Selling "AI" by name is weak: [7.2 % of people](https://kun.uz/en/news/2026/06/01/kazakhstan-leads-central-asia-in-ai-adoption-as-uzbekistan-struggles-with-low-usage-rates-0fddc4)
  in the country use such tools regularly. A ready answer in Uzbek is easier to understand.
- Frankfurt looks possible for personal data: Germany is one of
  [49 approved countries](https://kun.uz/en/news/2026/08/04/uzbekistan-approves-49-countries-for-simplified-personal-data-transfers).
  A lawyer should confirm it before outside users.

### Ideas to reject

| Idea | Why | Status |
| --- | --- | --- |
| Payments, forecasts, a phone app, more chart types, ties to every till program | Nobody outside has used the site yet, so each would be a guess | proposed |
| Becoming a till program | Others hold that place; a file exported from them is enough | proposed |

## 2026-12-24, ready for Vercel and hosted Supabase

The owner chose Vercel with hosted Supabase over a server, so that the site and the bot work without
their computer and free of charge. The code was changed for it and tested on the computer
([results](testing.md#the-site-the-way-vercel-runs-it)); nothing is published. The guide is
[deployment.md](deployment.md#vercel-and-hosted-supabase).

Decisions:

- One of the owner's unused Supabase projects was paused to make room, and a free one was opened in
  Frankfurt. It is still empty.
- Files go from the browser straight to Supabase everywhere, at home too. Two ways would need twice
  the tests, and people would use only one of them.
- What else depends on the host is a setting, not a second program: who brings the bot's messages,
  and whether a request waits for its preview.
- Sign-in codes moved from memory to the database, because copies of the API share no memory. The
  secret of the browser is kept there only as a hash.
- Vercel's scheduler calls an address of the site with a secret. Vercel prefers a private function,
  which needs a package of theirs in the app; this address can do nothing but forget expired codes.
- Package versions are written down twice, because Vercel's installer does not read
  `constraints.txt`. A test compares the two.

### Opportunities

| Idea | User value | Complexity | Business potential | Recommendation | Status |
| --- | --- | --- | --- | --- | --- |
| Publish it: [the first time](deployment.md#the-first-time-pending) | High: on day and night, reachable for others | Low: settings, no code | Needed for any beta | After the owner's yes to each step (asked on 2026-12-24: not now) | proposed |
| Prepare the preview from the file that was just checked, instead of fetching it again | Medium: the first look at a large file is faster, and half of the traffic to the API is saved | Low | A better first impression | Later, after measuring on the real site | proposed |
| Downloads straight from Supabase, like uploads | Low: matters only for large files on slow connections | Low | Low | Later, if someone meets the limit of 300 seconds | proposed |
| Python packages in a layer of their own in the API image | For the owner: after a change in the code `npm run site:start` takes seconds and needs no internet | Low | None | Now | proposed |

### Weaknesses

| Weakness | Consequence | Recommendation | Status |
| --- | --- | --- | --- |
| Never run on Vercel; two of its parts are beta, and Supabase's pooler is untried | The first deployment may need corrections | Look at everything on the new address before telling anyone | proposed |
| Free plans are paused over a monthly limit and make no backups; Vercel's is for non-commercial use | The site can stop for up to 30 days, and lost data stays lost | A weekly copy at home; paid plans before the product earns money | proposed |
| Each copy of the API prepares its own previews and counts its own requests per minute | The first look at a large file sometimes waits twice; the limit is looser than its number | Accept for a few people; a limit at Vercel's firewall before a launch | proposed |
| A bot belongs to one site | Once the public site has it, the Telegram button at home stops working | A second bot for the computer | proposed |
| Vercel gives the web app the API's secrets too | A hole in the web app would reach more than on a server | Accept; the database login is a restricted one | proposed |

### Ideas to reject

| Idea | Why | Status |
| --- | --- | --- |
| Vercel's own file storage | A second place for private files, with its own rules about who may read them | proposed |
| Redis for codes and limits | One more service and account. The database holds the codes, and limits per minute matter only with many people | proposed |

## 2026-12-24, the site and the bot always on, free of charge

The owner asked for the bot to work whenever the site works, connected to Supabase, without
interruptions and free of charge. A comparison of paid servers was stopped at that point.

Decisions:

- The bot stays part of the API. Where the site runs the bot runs, and there is nothing to keep in
  step.
- On the owner's computer the production images now run in Docker beside the local Supabase
  (`npm run site:start`). They need no open window and come back after a crash
  ([results](production-testing.md#always-on-on-one-computer-2026-12-24)).
- The site at home stays with the local Supabase. For Telegram codes a hosted one has to reach the
  site from the internet, and at home the site has no public address. Vercel gives it one (above).

### Opportunities

| Idea | User value | Complexity | Business potential | Recommendation | Status |
| --- | --- | --- | --- | --- | --- |
| Vercel and hosted Supabase, without a server | High: on day and night, reachable for others, no bank card | Medium: five changes in how files, codes and the bot work | Needed for any beta; the free plan is for non-commercial use | Now | the owner's idea, approved 2026-12-24; built (above), not published |
| The free server from Oracle ([facts](deployment.md#the-free-server-from-oracle-set-aside-2026-12-24-for-vercel)) | The same, but a bank card is needed and free accounts have been closed without warning | Medium | The same | Only if Vercel does not work out | set aside 2026-12-24 |
| Docker starts with Windows | High for the owner: the site returns after a restart of the computer | One setting | None | Now, by the owner | proposed |
| Supabase on a server of our own | Medium: no limit of two projects, no pause after a quiet week | High: backups and updates become our work | Low | Only if the free hosted project does not fit | proposed |

### Weaknesses

| Weakness | Consequence | Recommendation | Status |
| --- | --- | --- | --- |
| The computer is a laptop: it sleeps when the lid is closed, and on battery after 3 minutes | The site and the bot are off meanwhile | Keep it plugged in and open until the move to Vercel | proposed |
| The data is on this computer only | A broken disk loses it | A weekly copy to another disk before real use | proposed |
| Nobody hears of it when the site is down | It is noticed late | An alert, together with the move | proposed |

### Ideas to reject

| Idea | Why | Status |
| --- | --- | --- |
| Free hosts that put an app to sleep when nobody visits | The bot would sleep with it | proposed |
| Moving the bot out of the site, for example into a Supabase function | It would answer while the site is off, when a code opens nothing | proposed |

## 2026-12-24, sign-in with Google and a Telegram code

The owner asked for Google and Telegram in place of the password login, and for Telegram to work
with a code. How it works and how to set it up: [auth.md](auth.md). Results:
[testing.md](testing.md#sign-in-with-google-and-a-telegram-code). The real Google and the real bot
work on the owner's computer; on a public address they are untried.

Decisions:

- Both go through Supabase Auth, so sessions, tokens and row level security did not change.
  Passwords are switched off in Supabase itself, not only hidden.
- An older account with the same Google email goes on with its data. The beta invites a Google email
  or a Telegram username.
- Telegram's own login page was built first and worked. It asks people to confirm and gives no code,
  so it was replaced the same day.
- A code works only in the browser that asked for it. Codes were kept in memory at first; they moved
  to the database the same day (above).
- To Supabase our API is a Keycloak server. That needs no administrator key and no change to
  Supabase, and it works on a developer's computer too.

### Opportunities

| Idea | User value | Complexity | Business potential | Recommendation | Status |
| --- | --- | --- | --- | --- | --- |
| A hosted Supabase project for staging | High: beta users need a public address | Low | Needed for any beta | Now, after approval | opened 2026-12-24 (above) |
| A message in Telegram after each new sign-in | Medium: a stolen account is noticed at once | Low | Trust | Later, before a wider launch | proposed |
| Join Google and Telegram to one account in Settings | Medium: a second way in, and no second empty account by mistake | Medium | Fewer lost accounts | Later, before a wider launch | proposed |
| Notices through the bot, such as "your report is ready" | Medium: reaches people without an email; whoever has signed in already has the bot | Medium | More returning users | Later, once there is something to send | proposed |

### Weaknesses

| Weakness | Consequence | Recommendation | Status |
| --- | --- | --- | --- |
| A person can be talked into passing the code on | A stranger gets into the account | The bot warns with every code; add the message above | proposed |
| Whoever loses the Google or Telegram account loses this one | Support cannot safely give it back | Join the two (above) | proposed |
| A Telegram account has no email | It can be reached only on Telegram | Ask for a contact in Feedback if needed | proposed |
| Codes need Telegram | While it is down nobody signs in with a code; open sessions go on | Accept | proposed |
| All sign-ins reach Supabase from the address of the web server | Its limit per address is shared by all users | Raise it before launch | proposed |

### Ideas to reject

| Idea | Why | Status |
| --- | --- | --- |
| A code that works in any browser | With many people signing in at once, guessing would hit someone's code | proposed |
| Codes by SMS or through Telegram's paid service | Each code costs money, and people would have to give a phone number | proposed |
| Opening sessions with Supabase's administrator key | That key opens everyone's data and does not belong in the app | proposed |
| Made-up email addresses for Telegram users | They look real and reach nobody | proposed |
| Putting the local Supabase behind a public tunnel | Its administrator key is the same on every computer | proposed |

## 2026-12-23, after Phase 28 (beta preparation)

The beta features were built; nothing is deployed and nobody was invited ([beta.md](beta.md)).

Decisions: invitation and the maximum are enforced by a trigger on `auth.users` (a web-only check
could be bypassed); metrics are counted from existing rows, with no tracking added; no status page.

### Opportunities

| Idea | User value | Complexity | Business potential | Recommendation | Status |
| --- | --- | --- | --- | --- | --- |
| A sample sales file to try in one click | High for first use | Low | Better activation | Later, if beta users stall before uploading | proposed |
| A small admin page for invitations and feedback | Low for users | Medium | Saves operator time | Later, above about 30 users | proposed |
| Uptime and error alerts | High | Low | Required | Now, with staging | proposed |

### Weaknesses

| Weakness | Consequence | Recommendation | Status |
| --- | --- | --- | --- |
| Invitations are managed in SQL | Easy to mistype | Follow the runbook | proposed |
| An invited address is told apart from an uninvited one at sign-up | Someone who guesses addresses could learn who was invited | Accept for a small beta | proposed |
| Refused uploads leave no row | Upload success needs the logs too | Add a counter only if the logs prove unwieldy | proposed |

### Ideas to reject

| Idea | Why | Status |
| --- | --- | --- |
| Third-party analytics scripts | Sends behaviour outside, needs consent, and the counts already exist | proposed |

## 2026-12-23, after Phase 27 (production testing)

Phase 27 tested the production images on one laptop against the local Supabase stack. Nothing
is deployed. Launch decision: **not ready** ([production-testing.md](production-testing.md)).

### Opportunities

| Idea | User value | Complexity | Business potential | Recommendation | Status |
| --- | --- | --- | --- | --- | --- |
| A staging server and a hosted Free project, then rerun the Phase 27 checks there | High: nothing reaches users without it | Low to medium | Needed for any beta | Now, after approval of the cost | proposed |
| A check that lists files in Storage whose user no longer exists | Medium: privacy promise kept | Low | Low | Now, before the first outside user | proposed |
| Short database timeouts so a stuck database fails fast | Medium | Low, but needs hosted latencies | Low | Later, after staging measurements | proposed |

### Weaknesses

| Weakness | Consequence | Recommendation | Status |
| --- | --- | --- | --- |
| No staging or production run | Hosted RLS, e-mail, TLS and backups are unproven | Staging before the beta | proposed |
| No scheduled database or Storage backup | A lost server or project loses data | Schedule both and restore once | proposed |
| Requests wait 20-30 s when the database is frozen | Slow failure, busy workers | See the timeouts above | proposed |
| Real AI never validated | AI answers and summaries have unknown quality | Beta with AI off until checked | proposed |

### Ideas to reject

| Idea | Why | Status |
| --- | --- | --- |
| Calling the beta ready on local results | Local Supabase, a self-signed certificate and one laptop are not the hosted system | proposed |

## 2026-12-22, after Phase 26 (deployment preparation)

Details, files, commands and what was tested: [deployment.md](deployment.md). No commit was made. **Nothing was deployed; no account was created; nothing was bought; no AI provider was called.**

### Decisions made

- **One small server, three containers, hosted Supabase** instead of splitting across platforms. Reasons found on the providers' pages: Vercel Functions take request bodies up to 4.5 MB (our uploads are up to 50 MB and stream through the web app) and cannot hold the API's preview files and 360 MB jobs; Supabase Free pauses after a week and has no backups, so it is for staging only; Pro is $25 a month.
- **One API process, no shared rate-limit store.** The preview cache and the heavy-job slots are per process as well, so sharing only the limiter would not make a second instance correct, and one process measured sufficient (Phase 25). The AI daily ceiling and quotas are already in the database.
- **No CORS setting, no public API:** the browser never calls the API or Supabase.
- **Production refuses to start** with a missing database, Supabase address or key, a plain-http Supabase address, or the sample development password.
- **No error-monitoring service integrated:** none chosen, priced or approved; sending errors outside needs a privacy decision.
- **Rejected:** Kubernetes, microservices, a message queue, continuous deployment before a staging environment has been used.

### Improvements and opportunities (2 or 3)

| Idea | User value | Complexity | Business potential | Verdict |
| --- | --- | --- | --- | --- |
| First staging deploy on a Free Supabase project and a cheap server, run the smoke test, a real 50 MB upload, and the restore drill | High: turns prepared into proven | Low; needs your approval for an account and a domain | Required to launch | **Now** |
| Standalone Next.js build (web image 1.16 GB to a few hundred MB) and a maintenance page | Low | Low | Faster deploys | **Later** |
| Shared preview store plus shared limiter for more than one API instance | None until one server is not enough | High | Scale | **Later**, own phase with its own measurements |
| Integrated error monitoring and uptime alerts as code | Medium | Low | Faster incident response | **Later**, after a privacy decision |
| Kubernetes or a managed container platform per service | None measured | High | None | **Reject** |

### Weaknesses

- Nothing ran against a hosted Supabase project, a real domain or certificate, or GitHub; the CI file is parsed, not executed.
- A single server and a single API process: an outage is an outage.
- The recommended 2 GB settings are derived from measurements, not run at that limit.
- The Storage files are not covered by the database backup; a Storage backup is described, not tested.
- The restore drill worked locally but had two expected errors (documented); a real restore into a Supabase project is untested.
- Prices come from the providers' pages read on 2026-12-22; one server option was marked unavailable, so its price is unconfirmed.

### Next: Phase 27

Phase 27 follows the roadmap's numbering. Before any launch: run the staging deploy above and fix what it finds.

## 2026-12-22, after Phase 25 (performance)

Method, commands and every number: [performance.md](performance.md). No commit was made. The project has no
separate journal file; this section and the roadmap row are the record.

### Bottlenecks found (by profiling, not by guess)

| Bottleneck | Evidence | Fix |
| --- | --- | --- |
| Type detection checked every cell | Index of 300,000 rows 4.4 s | Remember seen values: 2.3 s |
| Cleaning counted per column and tested blanks per cell in Python | Clean 7.1 s, 30.6 s at 50 MiB | One pass; SQL blank test: 4.8 s, 22.6 s |
| Verifier parsed every cell again; `strip()` copies | Verifier 11.5 s of a report | Memo per distinct cell: 6.6 s |
| Three statements to open every request's session | 7.2 ms of an 11 ms request | One statement: 2.1 ms |

Not a bottleneck (measured, left alone): database queries under row-level security at 100,000 runs (≤ 22 ms), frontend payload and render, the AI prompt size for ordinary tables.

### Decisions made

- Answers must not change: a byte-identical comparison of the old and new pipeline is kept as `benchmarks/compare_results.py`.
- The verifier stays independent: it shares only the cell-parsing convention, as before.
- Limits for heavy jobs became settings with unchanged defaults. Rate limits, quotas and verification limits were not weakened.
- Rejected: a native XLSX reader (`lxml`), a result cache, a cache in front of the database, microservices: no measured need.

### Improvements and opportunities (2 or 3)

| Idea | User value | Complexity | Business potential | Verdict |
| --- | --- | --- | --- | --- |
| Shared rate-limit store and several API workers (Redis or the database), decided together with deployment | High once more than one process runs: today limits are per process | Medium | Required for any real traffic | **Now**, as part of Phase 26 (Deployment) |
| Prepared-statement cache for the API connection (2.3 → 0.6 ms a query) | Low to medium | Low, but breaks behind a transaction pooler, so behind a flag | Small | **Later**, after the deployment's pooler is chosen |
| Load message namespaces per route; index the preview sort column; load the chart library lazily | Low: hard navigation only, 190–590 ms sorts, one chart page | Low to medium | Small | **Later**, when production metrics show it |
| Native XLSX reader to cut the 7× slower index | Low | Medium; native dependency | Small | **Reject** for now |

### Weaknesses

- Measured on one busy laptop with one process: relative changes are reliable, absolute numbers are not a forecast.
- A very wide table (about 100 columns) cannot use the analyst with the default `AI_MAX_INPUT_CHARS` (it fails cleanly, before any provider call).
- A 50 MiB report takes 47 s and the verifier peaks at about 360 MB; with the default of 2 parallel reports a small server needs about 1 GB free.
- Heavy jobs beyond their slots are refused (`503 busy`), not queued: simple and safe, but a burst of users sees errors.
- Request limits are per process; with several workers a user's real limit is the sum.
- No real provider was called, so AI latency, token cost and any prompt shortening are unmeasured. Phase 19 baseline and Phase 20 summary validation remain open.

### Next: Phase 26 (Deployment)

Choose the host and the database pooler first, then decide worker count, the shared rate-limit store, the memory sizing of the four heavy-job limits, and run the scripts in `services/api/benchmarks/` once on the real hardware.

## 2026-12-21, after Phase 24 (comprehensive testing)

Details, commands and numbers: [testing.md](testing.md). No commit was made.

### What was done and what was not

- Done: coverage measured; 64 new tests: 40 API (18 unusual files through the whole chain, 3 report size boundaries, 6 simultaneous-request cases, a 13 MB file, the exact upload limit, 11 picture-type cases) and 24 end-to-end page and session checks; two defects fixed; Phase 20 large-file and 1 MiB tests, Phase 23 dependency audit and the Phase 21 price check done.
- Not done: any call to a real AI provider (Phase 19 baseline, Phase 20 summary validation), browser-driven tests of client components and mobile layouts, a 50 MB file run, load and penetration tests.

### Defects found

| Defect | Fix |
| --- | --- |
| A report that fits the app's 900,000-byte text limit but not the database's 1 MiB limit for the stored JSON ended as `422 invalid_value` | Mapped to `413 report_too_large`; nothing is left behind |
| The dashboard showed a disabled "New analysis (Coming soon)" button and "AI usage: Not tracked yet" although both features exist | Button removed, card links to Usage and limits |

### Improvements and opportunities (2 or 3)

| Idea | User value | Complexity | Business potential | Verdict |
| --- | --- | --- | --- | --- |
| A browser-driven e2e (Playwright) for upload progress, charts, cleaning and mobile | High: the largest untested surface | Medium; new dependency | Fewer regressions | **Later** (Phase 25 or 26, needs approval to add the dependency) |
| A CI file running lint, types, unit suites, `npm audit` and `pip-audit` | Medium | Low | Catches breakage without anyone remembering | **Now**, once a remote exists |
| Run the real-provider baseline | High: decides what the AI work should improve | Low, but costs money | Evidence for pricing and quality | **Later**, when the account is funded and you approve cost, model and number of requests |
| A synthetic "chaos" generator that mutates files at random | Low beyond the 18 cases | Medium | Low | **Reject** for now |

### Weaknesses

- Passing tests prove handling, not usefulness: every AI answer in the suite is scripted.
- The web unit coverage figure (82 %) counts only files that unit tests import; the rest is covered by e2e, which is not instrumented.
- e2e tests act like a browser without JavaScript: client-side behaviour is checked by hand only.
- An interrupted run can leave `test-` or `e2e-` users in the local database.
- The price flag remains unverified; cost accuracy against an invoice is untested.

## 2026-12-21, after Phase 23 (security)

### What was done and what was not

- Done: an audit of Phases 1 to 22 and the fixes it justified; see [security.md](security.md). New: a per-user request limit, security headers on the API and the pages, a nonce-based Content-Security-Policy, one same-site rule for every state-changing web route, a cap on security-log writes, quieter HTTP logs, and security tests.
- Not done: Python dependency audit (`pip-audit` not installed), penetration test, shared rate-limit store, token revocation, removal of `unsafe-inline` styles.
- Still open from earlier phases and kept separate: the Phase 19 real-provider baseline, real-provider validation of the Phase 20 AI summary, the Phase 20 large-file and 1 MiB boundary tests. No real provider was called.

### Engineering improvements made

| Improvement | Why |
| --- | --- |
| The test that walks the OpenAPI document and expects 401 on every route | A new route cannot be added without authentication unnoticed |
| A test that pins which database functions run with elevated rights and who may call them | A later migration cannot quietly widen access |
| One origin check in the proxy instead of one per route | New routes are protected by default |

### Opportunities

| Idea | User value | Complexity | Business potential | Recommendation | Status |
| --- | --- | --- | --- | --- | --- |
| Shared rate-limit store (or gateway limit) for several API instances | Protects availability at scale | Low to medium | Needed before real traffic | Later, with deployment | proposed |
| Short-lived token revocation on sign-out and deletion | Closes the one-hour window | Medium (lookup per request or key rotation) | Medium | Later | proposed |
| Dependency audit and a secret scan in CI | Catches known issues early | Low | High for trust | Now, with the first CI | proposed |

### Weaknesses of the current implementation

| Weakness | Consequence | Recommendation | Status |
| --- | --- | --- | --- |
| Limits are per process | With two instances the ceiling doubles | Shared store or gateway | proposed |
| Python dependencies not audited | Unknown known-CVEs | Run `pip-audit` before release | proposed |
| `style-src 'unsafe-inline'` | Style injection is possible, script is not | Move inline styles to classes when touched | proposed |
| Tokens outlive sign-out for up to an hour | Nothing readable, but a stale session looks alive | Revocation (above) | proposed |

### Ideas to reject

| Idea | Why | Status |
| --- | --- | --- |
| A regex filter as the main defence against prompt injection | It cannot be complete; structure (no tools, validated plan, checked numbers) is what bounds it | proposed |
| Blocking by IP in the API | Shared addresses and proxies make it unreliable; the user id is the key | proposed |
| Giving the API a service key to simplify deletion or admin work | It would remove the property that makes a bug in the API unable to read all data | proposed |

### Decisions taken in Phase 23

- The limit key is the user id, applied after the signature check; no limit is applied before sign-in.
- The policy forbids script without a nonce and forbids the page from calling any other host.
- Findings were fixed only when verified; no test was weakened.
- No migration was needed; the database posture is pinned by a test.

## 2026-12-20, after Phase 22 (user settings)

### What was done and what was not

- Done: a Settings page with Profile (name, picture), Preferences (language, theme), Notifications (preferences), Security (sign-in details, sign out of other devices, activity record) and Privacy and data (account deletion); see [settings.md](settings.md).
- Not done: notification delivery (no e-mail or push exists), a list of active sessions (Supabase Auth offers none), a deletion grace period, a data export, audit of dark theme on every screen.
- Still open from earlier phases and kept separate: the Phase 19 real-provider baseline, real-provider validation of the Phase 20 AI summary, the Phase 20 large-file and 1 MiB boundary tests. No real provider was called.

### Engineering improvements made

| Improvement | Why |
| --- | --- |
| Account deletion in a fixed order (rows, then files, then the auth user) with guards in the database function | A storage failure leaves a retryable account, not files with no owner. Tested with a failing Storage |
| Settings validated by the API (strict, no unknown fields) and by database checks | The Data API cannot store an invalid theme or write an avatar timestamp for someone else |
| The theme is chosen by the server from the profile and written on `<html>` | No script, no flash, and the choice follows the user to every device |

### Opportunities

| Idea | User value | Complexity | Business potential | Recommendation | Status |
| --- | --- | --- | --- | --- | --- |
| E-mail notifications (usage at 80%, weekly summary) that honour the saved preferences | Medium to high | Medium: a sender, templates in two languages, unsubscribe, background jobs | Medium to high: retention | Later, with scheduled reports (Phase 16 in the proposed table) | proposed |
| Download my data before deleting | High for trust and for privacy rules | Medium: export of datasets, reports and results as a zip | Medium | Soon: the deletion screen already tells the user to download reports first | proposed |
| A grace period (for example 7 days) with cancel on deletion | Medium: protects against a mistake | Medium: needs a scheduled purge job, which does not exist | Low | Later, with background jobs | proposed |

### Weaknesses of the current implementation

| Weakness | Consequence | Recommendation | Status |
| --- | --- | --- | --- |
| Notification choices do nothing yet | A user may expect e-mails; the page says plainly that none are sent | Keep the notice until a channel exists | done (notice shown) |
| Deletion is immediate with no export | A mistaken confirmation loses everything | Data export first, then a grace period | proposed |
| A deleted user's access token still passes signature checks for up to an hour | The API then finds no profile and refuses, but other devices are not signed out at once | Accept, or make the token check look up the profile | proposed |
| Avatar bytes are not decoded | A file with a valid header and garbage body is stored; it only ever reaches its owner, as an image with `nosniff` | Decode and resize if avatars are shown to others | proposed |
| Dark theme audited on Settings, Usage and Dashboard only | Other screens may have small contrast gaps | Audit when the next screens are touched | proposed |

### Ideas to reject

| Idea | Why | Status |
| --- | --- | --- |
| Separate settings for retail, HR or students | One universal product; one settings page | proposed |
| Showing a fake list of sessions or devices | Supabase Auth does not provide one; invented data would mislead | proposed |
| Allowing SVG avatars | An SVG can carry script | proposed |

### Decisions taken in Phase 22

- Existing `profiles` is reused; four columns added, no new settings table.
- Language and theme are account settings, not only browser cookies.
- Security notices are shown as always on; they come from the sign-in service.
- Account deletion is immediate, confirmed by typing the e-mail, and removes files before the account.
- The API still holds no key that bypasses security; deleting the auth user goes through a guarded database function.
- The numbering of Phases 0 to 30 is untouched; a row for 22 was added with a note.

## 2026-12-20, after Phase 21 (usage and limits)

### What was done and what was not

- Done: usage recorded per operation (AI calls with provider, model, tokens, latency; analyses; reports; uploads and their size), configurable limits enforced on the server (daily, monthly, total, per file), estimated cost from a price table, plan definitions (only the free beta is active), a Usage screen in English and Uzbek, a minimal administrator API with an audit trail; see [usage.md](usage.md).
- Not done: payments, subscriptions or checkout (by design), an administrator screen, metering of charts, cleaning and previews, import of confirmed provider billing, a scheduler for `usage_prune`.
- Still open from earlier phases and kept separate: the Phase 19 real-provider baseline (blocked by an empty account balance), real-provider validation of the Phase 20 AI summary, the Phase 20 large-file and 1 MiB boundary tests. No real provider was called in this phase.

### Engineering improvements made

| Improvement | Why |
| --- | --- |
| Reserve, then settle or release, in one row under a per-user lock | The limit is checked before the money is spent, parallel requests cannot all pass the last unit, and the quota ends up with the provider's real numbers. Tested with 16 parallel reservations |
| An operator-wide daily ceiling on AI calls (`AI_GLOBAL_DAILY_REQUESTS`) | Per-user limits do not bound the total spend when many accounts exist. Its error reveals no numbers |
| Cost is `unknown` unless the provider reported tokens and the exact model has a price; a dated suffix is matched, a prefix never | `gpt-4.1-mini` was being priced as `gpt-4.1` by prefix; invented costs are worse than a gap. Retention (`usage_prune`), indexes and a unique provider request id were added with it |

### Opportunities

| Idea | User value | Complexity | Business potential | Recommendation | Status |
| --- | --- | --- | --- | --- | --- |
| Import the provider's own billing to turn `estimated` into `confirmed` cost | Medium: honest numbers for the operator | Medium: needs a provider billing API key and a mapping by request id | High once paid plans exist | Later, with paid plans | proposed |
| A limits screen for administrators (per user, per plan, change history) | Medium: support without SQL or API calls | Low to medium: the API exists | Medium | Later, with the admin phase; the shared admin list should replace `knowledge_admins` then | proposed |
| Warn a user at 80% by e-mail or in the product before work stops | Medium to high: fewer surprises | Low for in-product, medium for e-mail (needs background jobs) | Medium: a natural moment to offer a larger plan | Later; the 80% state already shows on the screen | proposed |

### Weaknesses of the current implementation

| Weakness | Consequence | Recommendation | Status |
| --- | --- | --- | --- |
| The seeded price is unverified | The estimated cost may be wrong | Now (owner): check it against the provider's price page and set `verified` | proposed |
| Charts, cleaning and previews are unmetered | Heavy use of these is invisible; only the datasets total applies | Later, when they cost something | proposed |
| The global ceiling takes one lock for all AI reservations | A throughput limit at much larger scale | Revisit with background jobs | proposed |
| Free beta numbers are a judgement, not measured | May be too tight or too loose | Review after real usage | proposed |
| `usage_prune` is not scheduled | Table grows until someone runs it | With scheduled jobs | proposed |
| Sizes in the UI stop at MB | 1 GiB shows as 1,024 MB | Small fix, any time | proposed |

### Ideas to reject

| Idea | Why | Status |
| --- | --- | --- |
| Letting the browser report its own usage or enforce limits | A user could change it; the server must decide | proposed |
| Charging per estimated token before the provider answers | The estimate is only a ceiling; settle with real numbers | proposed |
| Guessing token counts when a provider reports none | It would put invented numbers into cost and limits | proposed |

### Decisions taken in Phase 21

- One row per operation with a lifecycle; refused work and work the provider never processed count for nothing.
- Days and months are UTC; the screen shows UTC reset times.
- Limits, plans and prices are database rows; `NULL` means unlimited and `0` means off.
- Paid plans exist only as inactive definitions; no payment code.
- The administrator list is the existing knowledge-base one until a general admin phase; every change needs a reason and is audited.
- The numbering of Phases 0 to 30 is untouched; the roadmap row 21 was marked done with a note.

## 2026-12-18, after Phase 20 (reports)

### What was done and what was not

- Done: PDF and Excel sales reports (and reports of chosen calculations) in English and Uzbek, with history, download, deletion and owner-only access; the web screens (list, new, detail, download proxy); see [reports.md](reports.md).
- Not done: scheduled or e-mailed reports, sharing with a team, logo and templates, a screen for picking runs, background generation. An AI-written summary has only been tested with scripted model answers. The Phase 19 real-provider baseline is a separate task and is still blocked by an empty account balance; nothing here changes it.

### Engineering improvements made

| Improvement | Why |
| --- | --- |
| A report reuses earlier runs and their verification records instead of recalculating; a stored result edited after verification fails its hash check and is shown as failed | The numbers in a report must be the numbers already verified, and a second copy of a calculation is a second chance to disagree |
| Sales columns are detected from names and types, shown before the report is made and changeable; the report says when they were only guessed | A shop owner has no schema; a silently wrong amount column would make every number wrong |
| Failed numbers are withheld everywhere (stored content, PDF, Excel, AI input); Excel holds only text cells; personal-looking columns need a confirmation; a time budget skips and labels late sections; a failed render or upload leaves no row and no file | A document is copied and forwarded: it has to be safe and honest when it leaves the product |

### Opportunities

| Idea | User value | Complexity | Business potential | Recommendation | Status |
| --- | --- | --- | --- | --- | --- |
| Scheduled weekly sales report sent by e-mail (Telegram later) | High: the owner gets numbers without opening the product | Medium: needs background jobs, retries, unsubscribe, e-mails in Uzbek | High: the habit that keeps a small shop subscribed | Later, with the production foundations and the roadmap's scheduled-reports phase | proposed |
| Period comparison (this month against last) and plain-language "what changed" | High | Low to medium: the engine has `compare`; needs a rule set for findings | Medium | Now-ish: next small step, findings stay rule-based and verified | proposed |
| Share a report with a team member or an accountant by a link that expires | Medium | Medium: needs sharing and access rules the product does not have | Medium | Later, with teams and roles | proposed |
| Branding (logo, colours) | Low to medium | Low | Medium for agencies | Later | proposed |

### Weaknesses of the current implementation

- Generation runs inside the request: two at a time, a time limit, no queue. A large file or a busy server gives `report_busy` or skipped sections instead of a finished report later.
- Only the owner can see a report; there is no sharing.
- The quality section is skipped when a file has no stored profile yet.
- Amounts have no currency; the report says so.
- PDF layout was checked by eye on generated samples; there is no automated visual test.
- The AI summary has never been produced by a real model, so its wording is untested.

### Ideas to reject

- A report that lets the AI write its own tables or numbers: it would break the rule that every number is the engine's and checked.
- Charts rendered from rows at download time: it would put file rows in the report path and recalculate.

### Decisions taken in Phase 20

- A finished report is an immutable snapshot of aggregates; changing the file means making a new report.
- Sync generation first; background jobs wait for the phase that needs them.
- The real-provider evaluation stays documented only in [ml-lab.md](ml-lab.md) and Phase 19.

## 2026-12-18, after Phase 19 (GPU and ML lab)

### What was done and what was not

- Done: an experiment environment kept apart from the product (`experiments/`, results, pinned models and runtime), a runner that records model, revision, hashes, prompts, settings, hardware, timing, memory and every case, and two open models measured on the laptop CPU (Qwen2.5 0.5B: 2/90 cases, 1.5B: 0/30).
- Not done: the real-provider baseline (no key; the owner declined for now), any GPU run (the notebook is written and untested on Colab), any training. Nothing was simulated.
- Fine-tuning is **not justified yet** and was not prepared; see [ml-lab.md](ml-lab.md).

### Engineering improvements made

| Improvement | Why |
| --- | --- |
| Every model answer is saved as it arrives and reused when a run is repeated | A run is hours long and the laptop slept and restarted twice; the first hour of results was lost once |
| A limited run is a sample over categories and languages | `--limit 5` meant the first five ids, all one category; the real-provider run (5 cases by default) would have measured nothing representative |
| Pinned artifacts: model revision and SHA-256, runtime image digest; a run refuses a changed file | Two downloads were cut short and would have produced silently wrong results; the hash check caught both |
| The evaluation records the model's own output, the plan problems, memory and per-call timings | The first runs said 0%; without the raw answers there was no way to tell a broken harness from a weak model |

### Opportunities

| Idea | User value | Complexity | Business potential | Recommendation | Status |
| --- | --- | --- | --- | --- | --- |
| Real-provider baseline run | High: the bar every alternative is judged by | Low, small cost | High | Next | proposed |
| 7B-class open models on a Colab GPU | Medium to high: a possible lower-cost, self-hosted path | Low (notebook exists) | Medium | Next | proposed |
| Cap list sizes in the plan schema | Medium: stops runaway outputs on weak or slow models | Low, but changes what the real provider is sent | Low | Later, with the baseline to confirm no harm | proposed |
| Fine-tuning a small model on analytics plans | Unknown until the baseline and a 7B result exist | High | Medium | Later, only if the conditions in ml-lab.md are met | proposed |
| Replacing the production provider with an open model | None shown | High | Negative without evidence | Reject for now | rejected |

### Weaknesses

| Weakness | Consequence | Recommendation | Status |
| --- | --- | --- | --- |
| No real-provider number exists, after phases 13 to 19 | The product's AI quality is unmeasured | Run the baseline before any real user | proposed |
| Small samples (90 and 30 cases, synthetic, written by the implementer) | Wide intervals; blind spots shared with the product code | More cases and a second author | proposed |
| Strict plan matching | A different valid plan counts as wrong; hosted models may score lower than they deserve | Accept alternatives for the baseline analysis | proposed |
| Timings come from a laptop CPU sharing memory with database containers | Not server figures | Re-measure on the chosen hardware | accepted |
| Windows blocked the native llama.cpp binary | The runner needs Docker on this machine | The container route is documented; the security policy was left unchanged | accepted |
| Notebook untested on a GPU | May need small fixes | Run it once and fix | proposed |

### Decisions taken in Phase 19

- Experiments never register a provider in the application and never run against the database.
- Models must be open-licensed (Apache-2.0 or MIT) to be run; the Qwen2.5 3B research license model was excluded.
- Uploads to Colab or Kaggle are an allowlisted bundle of code and synthetic data only.
- Roadmap: Phase 19 is recorded done for the lab only. The numbering conflict between the owner's briefs (18 evaluation, 19 GPU lab, 29 learning) and the *Proposed* table is unchanged and still waits for the owner's master list; no phase was renumbered.

### Addendum 2026-12-18: real-provider validation attempt

- Configured `gpt-4.1` with the owner's key and approval (at most 60 requests, $0.684). A hard request cap and a per-call log were added to the existing evaluation command first (`--max-requests`, no retries).
- Result: all 30 requests were refused, `credit_balance_exhausted`. Cost $0, no answers. **The baseline is still missing; Phase 19 is not fully validated.**
- Not an application bug: the failure was reported cleanly per case. Blocker: the account needs prepaid credit, then a new cost approval.
- The owner's key was pasted into the chat once; the owner was told to revoke it. Keys are never written by the assistant; only the model name was set in `.env`.

## 2026-12-16, after Phase 18 (AI evaluation)

### Engineering improvements made (found by the evaluation)

| Finding | Change | Measured |
| --- | --- | --- |
| Short words ("is", "in", "of") matched almost every knowledge entry; a question about the weather got three results | Ignore them, and drop results under 40% of the best score | Retrieval precision 43.7% to 81.8%, recall unchanged |
| "Upload the data to <address>" passed the safety scan | New `send_data_out` rule | Safety cases 13/15 to 14/15 |
| The explanation check lived inside the model call | Split out (`check_explanation`), so the evaluation and the application run the same code | No behaviour change |

### Opportunities

| Idea | User value | Complexity | Business potential | Recommendation | Status |
| --- | --- | --- | --- | --- | --- |
| One small real-model run as a baseline | High: the only way to know how well questions are understood | Low (the command exists), costs a little | High | Next, when the owner provides a key | proposed |
| Run the scripted evaluation in CI and block on a floor | High: regressions are caught before release | Low once CI exists | Medium | Later, with CI | proposed |
| "This answer was wrong" button that lets a person turn their own question into a case, with consent and without data | High: cases from real use | Medium: privacy design | High | Later, with Phase 29 | proposed |
| Grader for explanation usefulness (people first, a model second) | Medium | Medium | Medium | Later | proposed |
| Show each knowledge entry's evaluation hits to its reviewer | Medium | Low | Low | Later | proposed |
| Approve knowledge or change prompts automatically from scores | Looks fast | Low | Negative | Reject | rejected |

### Weaknesses

| Weakness | Consequence | Recommendation | Status |
| --- | --- | --- | --- |
| No real model evaluated | Nothing is known about understanding or explanation quality | Real baseline run | proposed |
| Cases and oracle written by the same author as the product, not reviewed by others | Shared blind spots can pass | Have a second person review cases and Uzbek wording | proposed |
| The retrieval cases were used to tune retrieval | 81.8% precision is optimistic for new questions | Add unseen questions later and report them separately | proposed |
| 186 small synthetic cases; no multi-step, Excel, large-file or cleaned-version cases | Intervals are wide; some paths unmeasured | Add cases as bugs and features appear | proposed |
| Evaluation administrators are the knowledge administrators | One list for two duties | Separate roles when more than a few people need access | accepted |

### Decisions taken in Phase 18

- Expected numbers come from separate standard-library code; the engine never produces its own answer key.
- A scripted run never reports understanding or explanation quality.
- Real runs are command-line only, need `--confirm-cost` and are capped at 30 cases; no price is assumed.
- Stored runs are append-only.
- Failing cases that show a real gap stay in the set.
- Numbering: the brief names this Phase 18 and Phase 19 GPU experiments; the *Proposed* table uses 18 and 19 for other things. Both are kept; the owner's master list is still needed.

## 2026-12-16, after Phase 17 (Analytics Knowledge Base)

### Engineering improvements made

- Retrieval is guarded three times: the query asks only for the live approved version of a live entry, row level security hides everything else from users, and the text is scanned again at retrieval, so a version forced to `approved` in the database with hostile text is still not given to the AI.
- Wording is immutable in the database (trigger), and every review step is written to `knowledge_events` by the database, not by application code.
- The model's sourced statements are separate from its interpretation: `domain_notes` carry a citation that the server checks (real label, no number that is not in the source or the results); the rest of the explanation is still held to "numbers must come from the engine".
- A failing or disabled knowledge base never stops an answer (`knowledge.state` says why).

### Opportunities

| Idea | User value | Complexity | Business potential | Recommendation | Status |
| --- | --- | --- | --- | --- | --- |
| Retrieval quality test set (question, expected entries) run on every change, then embeddings only if keyword retrieval misses | High: guidance is only useful when it is found | Low for the test set, medium for embeddings | Medium | Later, with Phase 18 | proposed |
| Private team knowledge ("our margin means gross margin after returns") with its own screen and import | High for teams: the AI learns the company's definitions without any training | Low: scope, RLS and API exist; a screen and workspace picker are missing | High: a reason for teams to stay | Later, first request from a team | proposed |
| "Unanswered topics" report (which method questions found no guidance), without storing the questions' text | Medium: tells authors what to write next | Medium: privacy design needed | Medium | Later, with Phase 29 and consent | proposed |
| Freshness review: flag official-docs entries whose `retrieved_on` is old | Medium | Low | Low to medium | Later | proposed |
| AI drafts entries from documents for a person to review | Medium | Medium | Medium | Later, only as drafts through the same review; not in this phase | proposed |
| Autonomous crawling, AI auto-approval, learning from user questions | Looks fast | Low | Negative: untrusted text becomes trusted without a person | Reject | rejected |

### Weaknesses of the current implementation

| Weakness | Consequence | Recommendation | Status |
| --- | --- | --- | --- |
| The starter text was written by the assistant and has not been reviewed by a domain expert or a native Uzbek editor | "Approved" means a person pressed approve, not that the content is verified | Read it before approving; have an Uzbek speaker review the 21 Uzbek entries | proposed |
| Keyword ranking with six-letter stems | Misses synonyms and unusual Uzbek forms; may rank loosely related entries | Add tags, then the Phase 18 test set; embeddings only if still missing | proposed |
| The safety scan is pattern based | A cleverly worded injection can pass it | Accepted: text is always quoted data, the model has no tools, numbers come from the engine; do not widen what the model can do | accepted |
| Retrieved text (including private entries) is sent to the AI provider | Confidential wording leaves the server | Said in the docs; same trust boundary as column summaries; do not put secrets in private knowledge | accepted |
| Administrators are rows in a table edited only with database rights | Adding a reviewer needs an operator | Fine for now; reviewer groups and a screen before more than a few people review | proposed |
| Reviewers show as short ids | Hard to read who approved | Show names once teams exist | proposed |
| Not run against a real model; only scripted answers | Real prompts with `guidance` may behave differently (for example, citing labels wrongly, which the server drops) | One run with a real key before the first user | proposed |
| Up to 600 approved entries are read per question | Fine for hundreds, wasteful for thousands | Cache or index when the corpus grows | proposed |

### Decisions taken in Phase 17

- Knowledge is reference text: no number from it may reach an answer, and verification ignores it.
- Nothing becomes trusted automatically; the author cannot approve their own version unless `KNOWLEDGE_SELF_APPROVAL=true`.
- Administrators cannot be created through any API or browser path.
- No vector database, no crawling, no training on customer data.
- The roadmap is unchanged; Phase 17 is recorded as done, and the brief's names for 18, 19 and 29 are added beside the existing table with the numbering conflict noted.

## 2026-12-16, after Phase 16 (Verified results)

### Engineering improvements made

- Verification is a separate immutable record store (`result_verifications`), not a flag on the answer.
- One canonical result hash ties a displayed result, its run, its dataset hash and its plan step together.
- Cheap invariant checks (no data needed) are separate from the second calculation, so a contradicting result fails even when the table is too large to recalculate.

### Opportunities

| Idea | User value | Complexity | Business potential | Recommendation | Status |
| --- | --- | --- | --- | --- | --- |
| Second calculations for crosstab, ratio, outliers, series, points, boxplot | Medium: fewer `unverified` results | Medium: each is a new independent implementation | Medium: "everything is verified" is a stronger promise | Later, one at a time with the operation that gets used most | proposed |
| Exportable audit report per answer (question, plan, runs, hashes, checks) for sharing or compliance | High for teams and regulated users | Low to medium: the data is already stored | High: a trust feature competitors lack | Later, with sharing/reports | proposed |
| Verification of cleaning runs (before/after counts recomputed) | Medium | Medium | Medium | Later | proposed |
| AI that marks or fixes its own results | None; breaks the rule | Low | Negative: destroys trust | Reject | rejected |

### Weaknesses of the current implementation

| Weakness | Consequence | Recommendation | Status |
| --- | --- | --- | --- |
| Cell parsing and filters are shared with the engine | A bug there would pass verification | Later: an independent parser or property tests against another tool | proposed |
| The check re-reads the table | About doubles the time on large files; capped by `VERIFICATION_MAX_CELLS` | Revisit with background jobs | proposed |
| Never run against a real OpenAI model | Prompt behaviour with the new status field is untested for real | Before the first user: one run with a real key | proposed |
| Old answers have no record | Shown as not verified | Acceptable; `POST /analysis-runs/{id}/verify` checks them again | accepted |
| A changed dataset hash fails instead of explaining which file was used | Confusing if it ever happens | Keep; it cannot happen without tampering | accepted |

### Decisions taken in Phase 16

- "Verified" appears only when lineage, consistency and every recalculated part passed.
- Unavailable verification (timeout, size, busy, error, unsupported) is `unverified`, never a pass.
- Failed results are hidden from the model and from the answer's tables; the failure and its expected and stored numbers are shown.
- The verifier uses plain Python, not the engine's pandas/DuckDB backends.

## 2026-12-15, after Phase 15 (AI Analysis Planner)

### Engineering improvements made

| Improvement | Why |
| --- | --- |
| One typed plan model (`StepSpec`, strict integers, bounded lists) and one `check` used for planning and again for confirmation | Phase 14 found out a step was impossible only when the engine refused it; now the reason is known and shown before, and a stored plan cannot run with more than it showed |
| `ask` split into `Prepared`, `make_plan`, `execute`, `confirm` | Phase 16 can verify between planning and execution; confirming does not call the model for a plan again |
| Unavailable data kept apart from a result of zero (`no_data`, `empty`) | An empty column or a filter that matches nothing used to look like "0" |

### Opportunities

| Idea | User value | Complexity | Business potential | Recommendation | Status |
| --- | --- | --- | --- | --- | --- |
| Evaluation set for planning (fixed datasets and questions with the expected plan, run against a real model) | High: plan quality is still untested on a real model | Medium | High | Now, as soon as a key is added | proposed |
| Edit a plan before confirming (drop a step, change a column) | Medium | Medium | Medium | Later | proposed |
| Steps that use the result of an earlier step ("the top city, then its monthly trend") | High | High: needs values passed between steps | High | Later (planner extension) | proposed |
| A plan library: saved plans re-run on a new or cleaned version | Medium | Medium | Medium | Later | proposed |
| Let the model write code for unsupported questions | Seems high | High | Risky | Reject: no arbitrary code, by decision | proposed |

### Weaknesses

| Weakness | Consequence | Recommendation | Status |
| --- | --- | --- | --- |
| Never run against a real model | Prompts and the Uzbek hints are untested where it matters | Evaluation set above | proposed |
| Steps are independent | "Top city then its trend" needs the user to ask twice | Later | proposed |
| Confirmation rules are fixed (requested, four or more steps, partly impossible) | Some users may want it always or never | A setting, when asked for | proposed |
| Type checks use the detector's column types | A text column that holds numbers is refused for sums | Fix cleaning or the detector, not the planner | proposed |
| Only column types and a stored profile are known to the planner | It cannot tell that a filter value does not exist in the data | Would need values: a data-sharing decision | proposed |

### Decisions taken in Phase 15

- Planning stays separate from execution; the plan is saved with the question, so a plan that
  waits for confirmation is a valid saved outcome (unlike a failure, which saves nothing).
- At most five steps per question (Phase 14: three). Four or more are shown first.
- A plan is read back from the database to run; the client sends only an id.
- The roadmap numbering note stands: the owner's Phase 15 is the Planner, the repository's earlier
  table lists Code Studio as 15. Both are kept and nothing was removed.

## 2026-12-15, after Phase 14 (AI Data Analyst)

### Opportunities

| Idea | User value | Complexity | Business potential | Recommendation | Status |
| --- | --- | --- | --- | --- | --- |
| Evaluation set: fixed datasets and questions with known right plans and answers, run against a real model on each prompt or model change | High: the plan quality is the whole product and is untested against a real model | Medium | High | Now: the next step, before more AI features | proposed |
| Charts from an answer (ready chart config from the same plan, drawn by the Phase 11 builder) | High: answers people can show | Low to medium: configs exist | High | Next, with readable results | proposed |
| Readable results: tables with column names and formatted numbers instead of the engine's raw shape | High | Medium | Medium | Now-ish (already on the roadmap) | proposed |
| Saved questions and re-running a conversation on a new or cleaned version | Medium | Medium | Medium | Later | proposed |
| Streaming answers | Medium | Medium | Low | Later | proposed |

### Weaknesses of the current implementation

| Weakness | Consequence | Recommendation | Status |
| --- | --- | --- | --- |
| Never run against a real model | The plan form and prompts are untested where it matters; wrong columns or operations are likely at first | Press the Settings test, then try real questions and build the evaluation set | proposed |
| Calculated results (labels, numbers) go to the provider when explanations are on | Some cell text leaves the server | The data-sharing decision is still the owner's; `AI_EXPLAIN_RESULTS=false` removes it | proposed |
| The number check is strict and shallow | A correct text with a derived number (a difference the model computed) is withheld; it cannot catch a wrong claim made with right numbers | Keep strict; add tolerance rules only with evidence | proposed |
| One dataset, one sheet from the screen | No questions across files | Later phase | proposed |
| Two model calls per question | Cost and latency double | Acceptable now; measure in the cost phase | proposed |
| Request limit is per process, in memory | Multiplied with several API processes | Shared store when scaling | proposed |
| `rows` is not available to the AI | "Show me the largest orders" cannot be answered | Intended: it would send raw cells; revisit with the data-sharing decision | proposed |

### Ideas to reject

| Idea | Why | Status |
| --- | --- | --- |
| Letting the model write SQL or Python for the main backend | Unbounded access and code execution; the fixed form is the safety | proposed |
| Letting the model state numbers freely and "verify" afterwards by hand | Defeats the point; numbers must come from the engine | proposed |
| Saving failed attempts as conversation messages | A history of failures that never answered; the form keeps the question instead | proposed |

### Decisions taken in Phase 14

- The AI plans and explains; the engine calculates. The plan is a fixed JSON form translated
  into the engine's own request models; no free text reaches the engine except filter values.
- No new tables: `conversations` and `messages` were extended; numbers stay in `analysis_runs`.
- A question and its answer are saved together and only on success.
- An explanation with a number the engine did not produce is withheld, not edited.
- File text (column names, labels) is only ever placed in data blocks, never in instructions.
- Cleaned versions are datasets, so original and cleaned are chosen like any dataset and
  labelled in the conversation.
- The numbering of Phases 14 to 17 and 21 in the brief and in the roadmap table still differ;
  nothing was removed or renumbered.

## 2026-12-15, after Phase 13 (AI integration foundation)

### Opportunities

| Idea | User value | Complexity | Business potential | Recommendation | Status |
| --- | --- | --- | --- | --- | --- |
| Evaluation set for AI answers (fixed datasets and questions with known answers, run on each prompt or model change) | High: the only way to know an AI answer is right | Medium | High: trust is the product | Now, with the first AI feature (Phase 14) | proposed |
| Usage and cost screen from `usage_events` (tokens per user, workspace and day; prices configurable) | Medium for users, high for the operator | Low: the data is already stored | High: needed before any paid plan | Later (the cost-tracking phase) | proposed |
| Second provider adapter (Anthropic or a local model) with automatic fallback | Medium: resilience, choice | Low to medium: the adapter contract exists | Medium | Later, when one provider's outage or price matters | proposed |
| Streaming answers | Medium: feels faster | Medium: needs a streaming contract and the web proxy | Medium | Later, with the conversation screen | proposed |

### Weaknesses of the current implementation

| Weakness | Consequence | Recommendation | Status |
| --- | --- | --- | --- |
| Never run against the real OpenAI API | Request and response shapes follow the published reference as read in this phase; a mismatch would show only on the first real test | Press "Test connection" in Settings with a real key and model before building on it | proposed |
| The request guard is in memory, per process | With several API processes the real limit is multiplied; a restart resets it | Move to a shared store when more than one process runs | proposed |
| No default model | The operator must choose one; a wrong name gives `ai_misconfigured` | Intended: model names change; keep it configuration | proposed |
| Model output is trusted only as text | Structured output is checked as JSON but not against the schema by us | Validate against the schema in the code that consumes it (Phase 14) | proposed |
| Token prices are not stored | Cost cannot be shown yet | Cost-tracking phase | proposed |

### Ideas to reject

| Idea | Why | Status |
| --- | --- | --- |
| An endpoint that forwards any prompt to the provider | A free AI proxy for anyone signed in; no control over content or cost | proposed |
| Storing prompts and answers in `usage_events` | Private data in a table meant for counting | proposed |
| Sending dataset contents to the provider "to test" | The data-sharing decision is still open | proposed |

### Decisions taken in Phase 13

- OpenAI through the Responses API with `store: false`; the model comes from `OPENAI_MODEL`,
  with no default. The key exists only in the API's environment (and the API container).
- Application code depends on `AIProvider`, `AIService` and the error classes, never on a vendor.
- Technical guards (timeout, retries, input size, output tokens, requests per minute per user)
  are configuration, not product quotas. No pricing was invented.
- Only a data-free connection check exists as an endpoint; no chat, planner, knowledge base or
  billing.
- Phase numbers in the brief (14 to 17, 21) differ from this repository's roadmap table, which
  was renumbered in Phase 12. Both are now written down; nothing was removed. The owner decides.

## 2026-12-15, after Phase 12 (history and project management)

### Opportunities

| Idea | User value | Complexity | Business potential | Recommendation | Status |
| --- | --- | --- | --- | --- | --- |
| Readable stored results: a table (and, where it fits, a chart) for each analysis, instead of formatted data | High: a history people can actually read and show | Medium: one renderer per operation shape; the data is already stored | High: makes analyses usable without the AI | Now-ish: the next step, with suggested charts | proposed |
| Open on another version: reopen a saved chart or analysis on a cleaned copy, matching columns by name | High after cleaning: no rebuilding | Medium: column matching and a clear refusal when columns differ | Medium | Later | proposed |
| Pinned and tagged projects, favourites | Medium: helps once there are dozens of projects | Low | Low for now | Later, when someone has more than a screenful | proposed |

### Weaknesses of the current implementation

| Weakness | Consequence | Recommendation | Status |
| --- | --- | --- | --- |
| A stored result is shown as formatted data | Correct but not friendly | Readable results (above) | proposed |
| Deleting a dataset deletes its charts and runs; nothing is kept as a tombstone | The history of a deleted dataset is gone (the audit trail keeps only who deleted what) | Keep: a chart or run with no dataset cannot be reopened anyway; the confirmation says what goes. Revisit if users ask to keep analyses | proposed |
| Activity is read from existing records | Deleted work leaves no line in the feed | Intended: the feed is not an audit log. Add a user-visible trail only if a need appears | proposed |
| Search is `ilike`, without a trigram index | Fine for one account's rows, slow for tens of thousands | Add `pg_trgm` when an account grows that large | proposed |
| Totals and counts are counted per request | Each project card runs five small counts | Fine at this size; cache or denormalise if the project list grows | proposed |
| Pages are not tried on real phones and other browsers | Only the built-in browser was used | Check before real users | proposed |
| Not tried beyond a few hundred rows of history | Paging and indexes are in place but not measured at scale | Measure with a large seeded account before launch | proposed |

### Ideas to reject

| Idea | Why | Status |
| --- | --- | --- |
| A separate activity table filled by every action | A second copy that can disagree with the data and keeps private titles after deletion | proposed |
| Soft-deleting projects and datasets (a trash) | Keeps private files after the user chose to delete them; needs retention rules first | proposed |
| Recalculating a stored result when it is opened | Would change what the user saw; the history must show what was worked out then | proposed |

### Decisions taken in Phase 12

- No new tables. The existing records and foreign keys already give the relationships and the
  deletion rules; only indexes were added.
- Lists share one helper (`db/listing.py`): fixed column names and orders in code, user text only
  as parameters, `%` and `_` in searches taken literally, `total` returned with each page.
- Filters and pages live in the address, with plain GET forms.
- "Succeeded" is shown only for runs whose status is succeeded; failed and unfinished runs
  have no result view.
- The "AI Mode" phase moved from 12 to 13 (and the later phases by one): this phase was
  chosen first. PRODUCT_VISION.md did not need to change.

## 2026-12-15, after Phase 11 (charts)

### Opportunities

| Idea | User value | Complexity | Business potential | Recommendation | Status |
| --- | --- | --- | --- | --- | --- |
| Suggested charts: three or four ready charts on a dataset page ("sum by city", "monthly trend"), chosen by fixed rules from column types | High: a chart without knowing what an axis is | Low: the builder and engine exist; rules only | High: value in the first minute | Now: the next small step (replaces "guided analysis") | proposed |
| Typed columnar cache built with the preview | High on large files: 3.5 to 5 s per chart becomes a fraction | Medium: a second cache, invalidated with the first | Medium: needed for dashboards | Later: before dashboards | proposed |
| Dashboards: saved charts on one page with shared filters | High for people who report regularly | Medium to high: layout, shared filters, many calculations at once | High: the reason to come back | Later: after the cache | proposed |

### Weaknesses of the current implementation

| Weakness | Consequence | Recommendation | Status |
| --- | --- | --- | --- |
| Every draw reads and calculates again, including on opening a saved chart | 3.5 to 5 s on a 50 MB file (measured, one user) | The typed cache | proposed |
| Charts share the two analysis places of a server | A third chart at the same moment is refused as busy | Production foundations; needed before dashboards | proposed |
| A chart belongs to one file; a cleaned version does not inherit it | The user builds it again for the new version | Later: "open on another version", matching columns by name | proposed |
| Zoom by touch and screen readers were not tried on real devices; only the built-in browser was used | Unknown behaviour on phones and other browsers | Check before real users | proposed |
| Downloads are made in the browser | No scheduled or server-side reports yet | With reports (Phase 15) | proposed |
| Lists show the newest 100 charts, without search | Older charts are hard to reach | Later: paging, search | proposed |
| Pie and donut over dates order slices by size, not by date | Reads oddly; a line or bar suits dates better | Keep; the builder's hints steer | proposed |
| Light theme only | No dark charts | With a dark theme, with its own validated colours | proposed |

### Ideas to reject

| Idea | Why | Status |
| --- | --- | --- |
| Letting users pass raw chart library options | A way to inject content, and unstable across versions | proposed |
| Dual axes | Invites false comparisons | proposed |
| 3D charts | Harder to read than the same data flat | proposed |
| Storing calculated values with a chart | A second copy of private data that goes stale | proposed |

### Decisions taken in Phase 11

- Apache ECharts, used directly (no React wrapper); reasons in [charts.md](charts.md).
- A saved chart is a description; values are recalculated from the file.
- Chart previews are not written to the analysis history: it would fill with every change in
  the builder.
- Charts are drawn on request ("Show chart"), not on every change, to spare the two places.
- Dashboards and the analysis-table screen, proposed for Phase 11 earlier, were outside the
  phase's scope and were not built.

## 2026-12-15, after Phase 10 (analytics engine)

### Opportunities

| Idea | User value | Complexity | Business potential | Recommendation | Status |
| --- | --- | --- | --- | --- | --- |
| Guided analysis: a few suggested questions per dataset ("sales by city", "monthly trend"), from column types and the profile, one click each | High for people who are not analysts | Low to medium: fixed rules, no AI; needs the Phase 11 screen | High: value in the first minute, and later the menu AI Mode picks from | Later: with Phase 11 | proposed |
| Typed columnar cache (Parquet or a DuckDB file) built with the preview | High on large files: most of the waiting goes | Medium: a second cache, invalidated with the first | Medium: makes dashboards, which run many analyses, practical | Later: before or with Phase 11 | proposed |
| Saved analyses: keep an operation and its filters, run it again on a new version or file | High for repeated reporting | Medium: matching columns by name | High: the base for dashboards and scheduled reports | Later: after Phase 11 | proposed |

### Weaknesses of the current implementation

| Weakness | Consequence | Recommendation | Status |
| --- | --- | --- | --- |
| Every request reads and parses the needed columns again | About 5 to 10 s on a 50 MB file (measured, one user) | The typed cache above | proposed |
| No screen: analyses run through the API only | Users cannot use them yet | Phase 11 | proposed |
| Runs inside the request, two at a time per server; no rate limit | A third concurrent request is refused; one user can keep both places | Production foundations | proposed |
| The time limit is checked between batches and DuckDB queries; a Pandas step is not interrupted | A run can overshoot by a few seconds | Keep: Pandas only handles small tables | proposed |
| History grows without limit and stores result values | Database growth; copies of some data | Later: keep the last N runs per dataset | proposed |
| Sums use floating point, rounded to 12 digits | Not exact to the last cent on very large totals | Keep; decimal arithmetic if accounting use appears | proposed |
| Slashed dates stay text, so such files get no trend | As above (Phase 9) | Let the user say which part is the day | proposed |

### Ideas to reject

| Idea | Why | Status |
| --- | --- | --- |
| A free formula or SQL box on this endpoint | It would run user text on the API server; that belongs to Code Studio with its sandbox | proposed |
| Polars as a third backend | Two backends already must be kept identical; nothing measured needs it | proposed |

### Decisions taken in Phase 10

- No background worker: not part of the request, and files up to 50 MB finish within the limit.
- Cells are read by one set of rules, shared with preview, profiling and cleaning; Pandas and
  DuckDB only calculate, and tests require the same answers from both.
- Pandas below 1,000,000 cells, DuckDB from there, chosen from a measurement.
- Outliers default to 3 x IQR, as in profiling, so the two never disagree.
- Ambiguous cases return `null` with a warning instead of a number.
- No new screen: charts and dashboards are Phase 11.

## 2026-12-15, after Phase 9 (data cleaning)

### Opportunities

| Idea | User value | Complexity | Business potential | Recommendation | Status |
| --- | --- | --- | --- | --- | --- |
| Suggested cleaning steps from profile findings: one click adds the step; preview and confirmation stay | High, especially for people who do not know what to clean | Low: fixed rules over findings already computed, no AI | Medium to high: a better first use | Now, as a small addition before Phase 10. Built for extra spaces, stand-ins and duplicate rows; capitals and impossible dates stay the user's choice | done (2026-12-15) |
| Saved cleaning recipes: run the same steps on next month's file, matching columns by name | High for repeated reports | Medium: saved steps, name matching, a clear refusal when columns differ | High: a reason to come back; the base for scheduled reports | Later, after Phase 10 | proposed |
| Background jobs for cleaning (and later analysis) | Medium: no waiting on a large file | Medium to high: a worker, its database role, job status | Needed for larger files and more users | Revised after Phase 10, which works without a worker: with scheduled reports or larger files | proposed |

### Weaknesses of the current implementation

| Weakness | Consequence | Recommendation | Status |
| --- | --- | --- | --- |
| Text starting with `=`, `+`, `-` or `@` is written to the cleaned CSV as it is | From an Excel source, a spreadsheet may run it as a formula when the CSV is opened | Now: warn in the preview. Rewriting such cells would change data without being asked | done (2026-12-15): warned; the cells are still saved as they are |
| Saving runs inside the request; the web app gives up after 120 s while the API carries on (inferred from the code, not reproduced) | On a slow server: an error shown although the version is saved, and a duplicate on retry | With background jobs | proposed |
| Slashed dates cannot be converted at all | Files with `03/04/2026` cannot get a date column | Later: let the user say which part is the day | proposed |
| Numbers look different in places in Uzbek (`2,005` and `2 005`) | Looks unfinished | Now: small fix. The cause: browsers without Uzbek number data; see `apps/web/src/i18n/browser-numbers.tsx` | done (2026-12-15) |
| Cleaned output is CSV of one sheet, at most 50 MB | Excel formatting and other sheets are lost; a result that grows past the limit is refused | Keep; revisit if users ask | proposed |
| Not run on a hosted environment; no CI, rate limiting or monitoring | Not ready for users outside the team | Production foundations, before the first outside user | proposed |

### Ideas to reject

| Idea | Why | Status |
| --- | --- | --- |
| AI that cleans data and applies the changes itself | Breaks "never change data silently"; AI Mode may suggest steps, the user confirms | proposed |
| Editing single cells like a spreadsheet | Not reproducible, leaves no useful history, and spreadsheets already do it | proposed |

### Decisions already taken in Phase 9

- The original file is never changed; a cleaned version is a new dataset linked to it.
- Saving requires a preview of exactly the same file and steps.
- Ambiguous values (`03/04/2026`, `1,200`, numbers with leading zeros) are never guessed.
- No Pandas for cleaning: the steps run on a throwaway copy of the preview index.

## 2026-12-28: the published site uses Google's free service

The owner chose this over a paid key and over AI for their own account only, after being told that
Google may read what anyone asks there and learn from it. Undo: `AI_PROVIDER=none` on Vercel, publish
again. Weakness: one small free limit for everybody. Later: a paid key with a no-training agreement
before the site is given to strangers (now: no; the owner does not want to pay). Rejected: hiding
the sentence about Google from the notice.

## 2026-12-28: "which ones?" lists the rows

Asked "which rows have no name?", the analyst could only fail. It now lists at most 30 rows of 6 columns,
with the number found. The rows are kept with the answer (the log of calculations keeps none) and are
never sent to the model. Weakness: no sorting, and no way to see more than 30. Later: sort by a column,
download the whole list (now: no). Rejected: letting the model write a query.
