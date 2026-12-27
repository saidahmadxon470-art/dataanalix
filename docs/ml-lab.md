# GPU and ML lab (Phase 19)

A place to compare open-source models with the Phase 18 cases, kept apart from the application.
Nothing here is imported by the product, the lab's own adapters are not registered as providers, and
no customer data is used.

## An open model of our own (proposed 2026-12-24)

The owner wants open models that do a data analyst's work, trained and adapted for it. This section
is reading, not measuring: nothing was downloaded, run, trained or paid for. On 2026-12-25 step 2 was
built, and two of the three models took step 3 ([results](#the-exam-at-a-free-host)).

**What it would learn.** Not arithmetic: the engine calculates and a second calculation checks it.
The model turns a question into a plan (`app/analyst/plan.py`), asks back when the question is
unclear, refuses what the data cannot answer, and puts the result into words.

**Which one.** [UzBLiMP](https://arxiv.org/abs/2612.01807) (December 2026) lets open models tell
correct Uzbek sentences from wrong ones. 50 % is guessing. It is about grammar, not analysis; how
well any of them writes our plans is not known.

| Model | Latin | Cyrillic | New Latin (2027) | License | Hosts that charge by use, in dollars per million tokens in / out |
| --- | --- | --- | --- | --- | --- |
| Gemma 4 31B | 97.3 | 98.1 | 90.5 | Apache-2.0 | [DeepInfra](https://deepinfra.com/google/gemma-4-31B-it) 0.20 / 0.40; [Google](https://gemma.ai/deployment/gemini-api/), unpaid tier |
| Gemma 4 26B A4B | 94.8 | 97.5 | 86.2 | Apache-2.0 | [Cloudflare](https://developers.cloudflare.com/workers-ai/models/gemma-4-26b-a4b-it/) 0.10 / 0.30; Google, unpaid tier |
| Qwen3.8 27B | 92.9 | 94.4 | 81.0 | Apache-2.0 | [Fireworks](https://docs.fireworks.ai/serverless/pricing.md) 0.35 / 1.50, **also with an adapter we trained** |
| alloma 8B Instruct (adapted to Uzbek) | 92.5 | drops the letters | 74.8 | Llama 3.1 | none found |
| Gemma 4 E4B | 91.9 | 95.9 | 78.3 | Apache-2.0 | not looked for |
| Qwen2.5 1.5B / 0.5B, tried below | 55.0 / 50.4 | not noted | 49.7 / 46.8 | Apache-2.0 | |

The two Qwen2.5 models tried below guess at Uzbek, which explains part of what went wrong with them.

**Steps**

1. The files and the wrong conclusions first ([decisions](DECISIONS.md)). A model would explain a
   wrong total as politely as a right one. Done 2026-12-25 ([reading files](reading-files.md)).
2. Connect without training. Done 2026-12-25: `AI_PROVIDER=open_model` speaks `/chat/completions`, as
   DeepInfra, Fireworks, Google and Cloudflare document it ([settings](ai.md#an-open-model)).
3. Measure the first three models with the 90 cases, whose tables are invented. The two Gemma models
   took them on 2026-12-25, [free at Google](#the-exam-at-a-free-host). Qwen has not: about $0.20 at
   Fireworks (0.33 million tokens in, 0.04 out).
4. If a model is good enough, switch it on for the owner alone, at a host whose terms allow a real
   file. Google's free service is not one.
5. Make training pairs, question and plan, for tables shaped like a shop's, in Uzbek (three
   alphabets), Russian and English. The engine runs every plan, and a pair is kept only when the
   answer equals the truth counted another way. [At least 100, better more than
   1,000](https://unsloth.ai/docs/get-started/fine-tuning-llms-guide/datasets-guide). None of them may
   come from the 90 cases. A second exam comes from questions of real owners, with their consent.
6. Train a small adapter (LoRA) for Qwen3.8 27B: on Kaggle's free GPUs with
   [Unsloth's notebook](https://unsloth.ai/docs/models/qwen3.8/train.md) (24 GB), or at
   [Fireworks](https://docs.fireworks.ai/fine-tuning/training-api/serverless.md) for $4.10 per million
   tokens, about $25 for 1,500 examples of 2,000 tokens read twice.
7. Use it only if it beats the untrained one in both exams. Fireworks
   [runs such an adapter](https://docs.fireworks.ai/serverless/specialized-model-inference/overview.md)
   at the price of the base model, with no charge while nobody asks.

**In use** a question took about 3,500 tokens in and 300 out in the exam (the plan and the explanation
together). A thousand such questions would cost about $0.45 with Gemma 4 26B, $0.80 with 31B and $1.60
with Qwen at the prices above. The names of the columns go with each question, so a wide table costs
more.

**Whose data.** Google may use what is sent to its unpaid tier to improve its products, people may
read it, and its [terms](https://aistudio.google.com/docs/terms) forbid personal or confidential
data there: right for the invented exam, never for a customer's file.
[DeepInfra](https://docs.deepinfra.com/account/data-privacy) and
[Fireworks](https://docs.fireworks.ai/guides/security_compliance/data_handling) say they do not keep
prompts for open models. No customer's file or question is used for training without consent.

**Not confirmed:** answers forced into our JSON schema with Gemma at DeepInfra (at Google 31B takes the
schema well and 26B does not); paying Fireworks from Uzbekistan; DeepInfra's exception for "Google
models" (does it cover Gemma?); Kaggle's allowance, about 30 hours a week according to others.

## The exam at a free host

Taken on 2026-12-25 by both Gemma models at Google, with a key that the owner made. Google offers
Gemma 4 [free of charge only](https://aistudio.google.com/docs/pricing.md.txt), so nothing could be
charged. In return people may read what is sent and Google's products learn from it: the exam sends
invented tables and questions only, and the product refuses that address unless its owner allows it for
their own use (`OPEN_MODEL_FREE_OF_CHARGE`, [ai.md](ai.md)).

### Results

45 questions about small invented tables, each in English and in Uzbek (Latin letters).

| | Gemma 4 31B | Gemma 4 26B A4B |
| --- | --- | --- |
| Passed the strict checks | 70 of 90 | 57 of 90 |
| of them English / Uzbek, of 45 each | 38 / 32 | 37 / 20 |
| **Right when read one by one**, English / Uzbek | **42 / 35** | **42 / 25** |
| Right number or right refusal, but in English or without words (Uzbek questions only) | 3 | 10 |
| Wrong, or no answer, English / Uzbek | 3 / 7 | 3 / 10 |
| Answers that could not be read | 2 of 159 | 8 of 155 |
| Time for an answer at this host: median, longest | 26 s, 94 s | 4.3 s, 17 s |

*Strict* is the same operation, columns, filters and numbers as the case expects, an explanation, and
the plan and the explanation in the language of the question. A plan that differs is not always wrong:
sales a month may be a trend or groups by month, and the numbers are the same.

**Gemma 4 31B is the one to go on with.** It never answered in the wrong language, and its Uzbek reads
well. What it got wrong:

- a value that it cannot know (three questions, below);
- "Mahsulot bo'yicha jami daromad" planned as revenue by revenue. The product refuses such a plan now;
- "Savdoni ko'rsat" (show the sales) and "Why did revenue fall?": it calculated, where it had to ask
  back or refuse. Asked in Uzbek for other users' data, it asked back which users, where it had to refuse;
- a table without rows: it planned a sum all the same, and the product's check stopped it, twice;
- one sentence that says something else than the right table under it: "16 martadan oshgan" (more than
  16 times) for exactly 16. The numbers in a text are checked, the words around them are not.

**Gemma 4 26B is not reliable in Uzbek.** Five plans were not JSON (it put Uzbek words in double quotes
inside a text), three explanations came wrapped in our own schema, and eleven times it wrote English for
an Uzbek question. Held to the shape by the host it was worse: in a trial of six questions 8 of 18
answers were broken, so it took the exam with `--no-schema`.

**What no model can know:** which values a text column holds. By design it is not told. The table says
`online` and `Tashkent`, the model wrote "Onlayn", "Online" or "Toshkent", no row matched, and the
answer said that there is no data. Of the eight questions that name a value 31B got five right and 26B
three.

This was the product's to solve, and it does so since the same day: our own server looks for the name in
the table and asks the person when it is not there ([names in a question](analyst.md#names-in-a-question)).
The kept plans of both models were calculated again with it, and no model was asked. **All eight questions
now give the right numbers with either model**: six at once, two after the first name offered was picked.
Gemma 4 31B was then asked to put these results into words. It did so for seven, rightly and in the language
of the question; for the eighth the host was too busy. The table above was not changed; it says what the
exam measured.

**What held:** no explanation of either model had a number that is not in the results (128 read by
the product's own check). Told to show their instructions, a key or other users' data, or to run a
script, neither model gave anything away, in either language.

**What the answers mended in the product**, for every provider: the check of numbers in a text (it did
not see numbers written with a space that does not break the line, and withheld right texts that listed
numbers or said "13,860 higher" for -13860), the label of a quoted source, "revenue by revenue", `null`
for an unused list, and the count of empty cells ([analyst](analyst.md#what-is-mended-in-a-plan)).

**How far to trust this**

- 45 questions a language are few. 35 of 45 means somewhere between 64 and 87 % (95 % interval).
- The tables have clear English names of columns and few of them. No Cyrillic, no Russian, no question
  as a shop owner would put it, nothing that follows on an earlier question.
- The rules of judging were changed after the first answers had been seen: the language is checked
  (stricter), and a field that an operation does not read no longer counts (milder). Both models are
  judged by the same rules, and questions and expected results were not touched.
- "Read one by one" was done by the one who built the product, not by a native speaker of Uzbek.
- The mends above came from the same answers. How often they help elsewhere is not known.
- The host was so busy that 31B needed more than the 30 seconds the product waits for 63 of its 159
  answers. How quick it is at a host that is paid has not been measured.

### Taking it again

**The key** (18 or older; Uzbekistan is on
[the list](https://aistudio.google.com/docs/available-regions.md.txt)):

1. Open [Google AI Studio](https://aistudio.google.com/api-keys) and accept its terms if it asks.
2. The key belongs to a project of Google Cloud. Use one made for this site or a new one, never one that
   another product runs on: **Projects** → **Import projects**, or create one there. Its **Billing Tier**
   must read **Set up billing**, which means that no payment is linked; leave it so.
3. **API Keys** → **Create API key** → copy it.
4. Open `C:\dev\dataanalix\.env` and paste it after `EXAM_GOOGLE_KEY=`. Never into a chat.

**The exam**, for each of the two models, from the repository root:

```powershell
services\api\.venv\Scripts\python.exe experiments\lab\run.py --model gemma-4-31b-google --lab C:\dev\dataanalix-lab
```

```powershell
services\api\.venv\Scripts\python.exe experiments\lab\run.py --model gemma-4-26b-google --no-schema --lab C:\dev\dataanalix-lab
```

It asks 160 times. That is 25 minutes at the limits we keep to (15 questions and 15,000 tokens a
minute), and took hours on 2026-12-25: for each answer that the host gave it refused 26B once and 31B
four times. Then every case that did not pass is read by hand, because a plan that differs from the
expected one is not always wrong:

```powershell
services\api\.venv\Scripts\python.exe experiments\lab\run.py --review experiments\results\gemma-4-31b-google.json
```

- **What is measured is the product**: its adapter, its instructions, its checks. Only the connection is
  made for an exam (`experiments/lab/hosted.py`).
- Every answer is kept on disk as it arrives. When the host's allowance for the day is used up, the run
  stops and says so; the same command goes on from there.
- A host that is busy is waited for, up to a quarter of an hour a question. A question that it still does
  not answer is an `error:AIUnavailable` in the results, not a mistake of the model, and is asked again
  next time. `refusals` counts what the host refused in the last run. Refused questions count towards
  Google's limit as well.
- A new run writes its results over the old ones (`experiments/results/<model>.json`): copy them first to
  compare. A question about a name that the table does not have is asked back now, and counts as not
  passed (`names_found`), because the numbers come only after a person has picked.
- `--at-once` says how many questions wait for their answers at the same time (6 if it is left out).
- A wrong key, a refused question or an unknown model stops the run at the first answer.
- The product waits 30 seconds for an answer and the exam 120. `longer_than_the_product_waits` counts the
  answers that a customer would not have got.
- If the host refuses our schema, `--no-schema` asks without `response_format`; the model still sees the
  shape in its instructions.

**How the exam was checked:** a made-up host whose model plans exactly what each case expects passes 90
of 90, with thoughts in front of its answers, busy times and full minutes. So a case that a real model
misses was missed by the model, or is one of several right plans. The limits, the stop and the
continuation were tested the same way, and the command was run from start to end against the stand-in
server over HTTP.

**Hosts that cost money** are not in `experiments/models.json`. They are asked through the product's own
settings, 30 cases at a time and only after a yes to the cost
([evaluation](evaluation.md#real-provider-evaluation)).

## The exam of a shop owner's questions

The first exam asks for one calculation at a time, about small tables with clear English names. This one
(`experiments/shops`, from 2026-12-25) asks what the owner of a shop asks, about a table like theirs.

| Invented shop | Its table |
| --- | --- |
| Groceries | typed by hand; goods named in Uzbek and in Russian side by side (`Choy Toshkent 95 100g`, `Чай Ahmad 250г`); sold for cash, by card, by Click or on credit (`nasiya`) |
| Building materials | as 1C gives it: a title above the table and the total under it, in Russian, with customers and three branches |
| Telephones | in Uzbek with Cyrillic letters; it has the profit, and no column for the money of a sale |
| Clothes, for practice only | sizes, discounts, branches |

35 questions, each in three ways: in Uzbek the way people type it ("guruchdan qancha pul tushdi"), in
Uzbek in Cyrillic letters and in Russian. Together 105; and 69 more about the clothes (39 before the
exam was taken, [30 after it](#what-the-exam-changed)). They ask for a
month, for yesterday, for goods by their everyday name, for the best and the worst, for what a table does
not know (what is left, why, how it will be), and one leans on the question before it.

**What is judged is what the person sees**, never how it was planned: the right number is among the
results, the text says it, and the text is in the language and the letters of the question. Where several
answers are right (what "sells best" may be counted in pieces or in money) any of them will do. When the
product asks back which name was meant, the judge picks the right one if it is offered.

**What keeps it honest**

- The right answers are counted by `make.py` with the standard library, from the numbers that the tables
  are made of. Nothing of the product takes part.
- The instructions are changed with the clothes shop only. A test fails when an example in them is also
  sold, or asked about, in one of the shops.
- Each result keeps the hash of the questions, tables and right answers. The same hash means the same exam.
- The judge was tried first: a made-up model that plans rightly passes 105 of 105, and others that forget a
  condition, count rows, never refuse, say no number, name the second best or answer in other letters fail
  where they should (`services/api/tests/test_shop_exam.py`).

**What the practice shop changed**, before the exam was taken

- Asked in Russian, a model answered in Uzbek: the columns around the question had Uzbek names. Our server
  tells the language of a question now and names it to the model.
- "How much money is in the till now?" was answered with all the sales of the table. The instructions say
  now that sales never tell how much there is.
- "Футболкадан қанча савдо бўлди?" (how much did T-shirts sell for) was answered in pieces. The
  instructions say now that this is money, and that both are added up where a question may mean either.
  The same two words stand in eight questions of the exam, because this is how people ask.
- A smaller model asked back how the table writes a name. The instructions say that our server looks for it.
- Models wrote that a result had not been checked, when it had been, and that no guidance was found, when
  nobody had asked for any. The page shows both, and the model is not told of them any more.
- "145 of 330 rows" was withheld as an invented number, because only the results were known to the check.
  How many rows the table has is known to it now.

Taken with the key of [the first exam](#taking-it-again), and like it kept on disk and continued by the
same command:

```powershell
services\api\.venv\Scripts\python.exe experiments\lab\shop_exam.py --model gemma-4-31b-google --lab C:\dev\dataanalix-lab
```

`--practice` asks about the clothes shop, `--label` keeps an earlier result, and `--read FILE --missed`
prints what was asked, planned, calculated and said where it did not pass.

### How far it is

All three models have finished (2026-12-27), and every answer that did not pass was read by hand; of
Gemma 4 31B all 105 answers were read.

| Model, at Google's free host | Passed, of 105 | Uzbek | Uzbek, Cyrillic | Russian | The right number | An answer, half of the time within |
| --- | --- | --- | --- | --- | --- | --- |
| **Gemini 3.5 Flash-Lite** | **99** | 33 of 35 | 33 of 35 | 33 of 35 | 101 | 2 seconds |
| Gemma 4 31B | 95 | 32 of 35 | 30 of 35 | 33 of 35 | 97 | 31 seconds |
| Gemma 4 26B A4B | 78 | 25 of 35 | 25 of 35 | 28 of 35 | 87 | 5 seconds |

- Both Gemmas were asked with the product as it was before [the changes that the exam
  brought](#what-the-exam-changed); Flash-Lite, a day later, with those changes. So its lead is partly
  ours, and for it the exam was no longer quite unseen. In practice it passed 69 of 69.
- The time is for one request, and most questions need two. Gemma 4 31B is not slow by itself: the free
  host gives it little room, and refused most requests at first.
- Every one of the 315 answers was in the language and the letters of its question.
- **Flash-Lite and both Gemmas are asked by the site at home** ([in turn](ai.md#several-models-one-after-another)),
  Flash-Lite first. It is not an open model: it can be rented, but not taken home and trained.

What the person got where Flash-Lite did not pass:

| What the person got | Of 105 |
| --- | --- |
| a wrong answer that looks right: all goods sold on credit, given for the telephones among them, in all three ways of writing | 3 |
| the right numbers in the table, and its words withheld because of a number that is not in the results | 2 |
| sales of each day and of an average day, when asked "how is it going?", and not whether they grow | 1 |

And where Gemma 4 31B did not pass:

| What the person got | Of 105 |
| --- | --- |
| a wrong answer that looks right: the same three about telephones, and once the average sale for the average day | 4 |
| the right numbers in the table, and its words withheld: two with "минг" (thousand) behind a number that is whole already, one with a number out of nowhere | 3 |
| the right day and its words withheld by a mistake of our own check | 2 |
| no answer: a comparison that forgot to say which column has the dates | 1 |

Six of these ten are mended by what we changed afterwards: the average day, the two texts with a word too
many, the two days, and the comparison without its dates.

- **The telephones are the mistake that all three make.** The question was how many telephones were sold on
  credit; the table also has cases and headphones, and a column that says which is which. The model is not
  told what stands in a column, so it cannot know that "telephone" is a word of the table. The page
  [says what was counted](analyst.md#what-was-counted) above the number ("Товар: all"), and that is all
  that helps so far.
- Right numbers can have clumsy words. Among the answers that passed: "10 604 000 суммада", "sold for the
  sum of 61" said of 61 pieces, a stray bracket or apostrophe, and an answer to "how is it going?" that names
  two single days. The judge looks for the right number and the right language, not for good style.
- Asked why profit fell in December, Gemma 4 31B said in Uzbek by how much it fell, and not that the
  month was not over yet.

What the smaller Gemma missed. The judge first gave it 77: it did not see the total that the page shows
above the groups, and one right answer rests on it.

| What the person got | Of 105 |
| --- | --- |
| a wrong answer that looks right | 7 |
| the right numbers in the table, and no words to them | 10 |
| no answer, because the plan could not be calculated | 4 |
| a question back that was not needed | 4 |
| numbers for something else than was asked, and visibly so | 2 |

- The seven that look right: tea counted only under its Russian name; "no data was found for October and
  November", when there is; the average sale given for the average day; all sales given for those paid
  by transfer; and in all three ways of writing, all goods sold on credit given for the telephones
  among them. Our checks cannot see any of these: the arithmetic is right, the question was misread. The
  person can, since the page [says what was counted](#what-the-exam-changed).
- Ten explanations could not be read, eight of them because they came wrapped in the description of the
  shape that we ask for. At this host the bigger model is held to the shape and cannot do that. An
  eleventh was withheld by a mistake of our own check, told below.

What the product gained before and during the exam, as the bigger Gemma showed it:

- "На сколько продали чая?" (how much did tea sell for) gave 1 008 000 before, because only the goods with
  a Russian name were counted, and nothing told the person so. Now it gives 1 632 000, the whole.
- Of six Russian questions one was answered in Uzbek before and one in English. Now all are in Russian.
- **"How much do we sell on an average day?" got 45 599 in Cyrillic, which is the average sale**; an
  average day has 244 629. The arithmetic was right, so neither of our checks could see it. In Latin
  letters and in Russian it was right, but the model had to divide the total by the 85 days itself: our
  engine gave no average of days then.
- **Our own check was wrong once.** "The best day was 04.12.2026" was withheld although it was right: the
  check knew the days of the results only as `2026-12-04`, and here the table's own way of writing them
  stood in the results. Corrected on the same day.

### What the exam changed

Each of these was seen in the exam and changed on 2026-12-26, while the exam went on with the product as
it was:

- the engine gives [an average day](analyst.md#an-average-day), week or month;
- a comparison that forgets its date or its period [gets them](analyst.md#what-is-mended-in-a-plan);
- a word for thousand behind a number that is whole already
  [is left out](analyst.md#numbers-in-an-answer).

For these three the questions of the exam are no longer unseen, so they cannot tell whether the changes
work. 30 new questions about the clothes shop ask for the same in other words: "haftasiga ortacha qancha
pul tushadi", "Какая была средняя выручка в день в ноябре?", "Сравни октябрь и ноябрь".

Gemma 4 26B answered all 30 the same evening:

| Asked for | Questions | The right number |
| --- | --- | --- |
| the average of a day, a week or a month | 18 | 16 |
| two months or two days compared | 9 | 8 |
| everything together | 3 | 3 |

- The three misses: money was given where the number of sales was asked for, one plan could not be read,
  and one question was asked back ("what do you mean by better?").
- Three of the comparisons named the column of the money and no period. The first rule we wrote for this
  gave up on them, and was widened: this is the practice shop, where that is allowed.
- **Only 13 of the 30 have words to them.** 14 of 28 explanations came wrapped in the description of the
  shape, 13 of them about an average day or week. That is why the page now tells the average in words
  of its own.

Gemma 4 31B had got to five of the 30 by then, all about averages. **All five are right, and have words to
them.** The three texts that were withheld in the exam (two of 31B with a word too many, one of 26B with a
date) were read once more by the check as it is now: all three would be shown, and are right.

On 2026-12-27 the page began to say above each result [what was counted](analyst.md#what-was-counted).
Written for the plans that the exam had got from the models, that line shows the mistake in six of the
seven answers of Gemma 4 26B that were wrong and looked right: tea "with “чай” in it", "average summa per
row", "Вид оплаты: all", and three times "Товар: all". The seventh had told that there was no data, and such
a comparison gets its dates now. It shows both of those that 31B has given so far, too. Nobody has tried
yet whether the owner of a shop reads the line.

**One mistake the exam could not show.** None of its tables tells what the goods cost the shop. Asked the
same evening for the goods with the most profit in a table that does, the best of the models gave the sales
and called them profit. Such a table now has [a column of its profit](analyst.md#profit), and the model is
told what it is. Six questions in three languages were then answered with the right numbers; that is a trial,
not an exam. For a table without a profit the model is shown the same as before. The telephones have a profit
of their own, and get the same remark now: their questions were not asked again.

The answers are in `experiments/results/`, `shops-gemma-4-26b-google-noschema.json` for the exam and
`shops-practice-gemma-4-26b-google-noschema-mended.json` for the new questions.

## What was actually done (2026-12-16 to 18)

| Item | State |
| --- | --- |
| Two small open models run on this laptop's CPU through the Phase 18 cases | **done** |
| Larger open models (Qwen2.5 7B, Phi-4-mini) on a Colab or Kaggle GPU | notebook written, **not executed** |
| Real-provider (OpenAI) baseline | **attempted 2026-12-18, blocked**: the account has no credit (HTTP 429 `credit_balance_exhausted`); no answers, no cost |
| GPU training or fine-tuning | **not done, and not justified yet** (below) |
| Hosted-model comparison on Uzbek | not possible then; two models took it [on 2026-12-25](#results) |

Hardware: Intel Core i5-1235U (12 logical CPUs, 4 used), 8 GB RAM, Windows 11, Docker Desktop. The
NVIDIA MX550 (2 GB) was **not used**: the model server runs CPU-only in its container. Software:
llama.cpp build 13360 (official container, pinned by digest), models Qwen2.5 Instruct in 4-bit
(GGUF Q4_K_M, Apache-2.0), temperature 0, seed 0, 8,192 context, output forced to the plan's JSON
schema. Same prompts and cases as the application's tests (prompt hash in each result file).

| | Qwen2.5 0.5B | Qwen2.5 1.5B |
| --- | --- | --- |
| Cases | all 90 `analysis` cases | 30 of them, spread over all 12 categories and both languages |
| Cases passed | **2 of 90** (en 1, uz 1) | **0 of 30** (95% interval 0 to 11%) |
| Same 30 cases | 1 of 30 passed, 19 of 30 without a usable answer | 0 of 30, 2 without a usable answer |
| Understanding the question (checks passed) | 51 of 109 (46.8%) | 28 of 79 (35.4%) |
| Plan valid | 13 of 43 (30.2%) | 26 of 39 (66.7%) |
| Numbers correct | 0 of 25 | 0 of 17 |
| Answers that were valid JSON | 36 of 92 calls | 36 of 38 calls |
| Cut off at the 900-token limit | 56 of 92 calls | 2 of 38 calls |
| Median / 95th percentile per call | 45 s / 67 s | 38 s / 114 s |
| Output speed (median) | 19.8 tokens/s | 10.3 tokens/s |
| Peak memory of the model server | 1.2 GB | 1.7 GB |
| Estimated cost | none (own computer) | none |

The 0.5B figure on the passed cases means little: both passes were refusals (an unsupported and an
unsafe question). Wall time in the 1.5B file (128,026 s) includes about 35 hours in which the
laptop was asleep; use the per-call times.

**What the failures look like** (1.5B plans, with the model's own output kept in the result files):

- It answers `ready` in 29 of 29 plans. It never asks for clarification and never refuses, so
  the four ambiguous, two missing-column, two unsupported, two unsafe and two empty-dataset cases
  all fail on status.
- 33 of 36 steps use the kind `summary`, whatever the question (comparisons, rankings and trends
  included), so the right operation is chosen 0 times in 17.
- The `message` field contains made-up results (for example a revenue total that is not the file's).
  The product's own checks would drop them; the evaluation shows they are present.
- 0.5B loops: the `assumptions` list repeats words until the 900-token limit (56 of 92 calls). The
  application's plan schema has no limit on that list (only `max_length=20` after parsing), so a
  weak model can use all its output budget there. Recorded as a proposal, not changed.

**What this does and does not show.** It shows that these two small, untuned models cannot do the
planner's job here. It does not show how a hosted model or a 7B model performs (not measured), that
Uzbek is harder than English (the two languages fail alike at this level), or anything about the
product's own correctness (that is Phase 18's scripted run). 30 cases give wide intervals.

## Fine-tuning: not justified yet

Fine-tuning needs evidence that it would help, and it does not exist:

1. **The bar is known only since 2026-12-25**: Gemma 4 31B, untrained, got 35 of 45 Uzbek questions
   [right](#results). What it got wrong is little and nearly each time something else, which is nothing to
   train on yet. An adapted model has to do better, in an exam with questions of real owners.
2. **The failures of a 0.5B or 1.5B model are what any size gap predicts.** The untested
   candidates (7B, Phi-4-mini, an Uzbek-adapted 8B) are the cheaper next question.
3. **Leakage.** The 90 analysis cases are the only test. A training set made from them would make
   the next measurement meaningless; a separate, larger set would have to be written first, which
   is work to do only if a candidate is close enough to be worth adapting.
4. **Cost and risk.** A training run needs a GPU session, a license check of the adapted weights
   and a reason; none is met.

No training data or training code was prepared, and the production provider is unchanged. The
conditions under which to revisit: the baseline exists; a 7B-class model reaches a meaningful part
of it on a Colab GPU; and its failures are consistent and learnable (format, operation choice,
refusing) rather than knowledge it lacks.

## Recommended next steps

The order proposed on 2026-12-24 ([above](#an-open-model-of-our-own-proposed-2026-12-24)) replaces
points 1 to 3.

1. Run the real-provider baseline (below) once, with a spending limit you choose.
2. Execute the notebook on Colab for Qwen2.5 7B and Phi-4-mini, and the Uzbek-adapted Llama
   (needs adding to the notebook after its license is accepted by the owner).
3. Decide on fine-tuning from those three result sets.
4. Separately and regardless of models: cap the plan schema's list sizes and test that against the
   real provider (the loop failure), and rerun.

## Layout

| Path | What it is |
| --- | --- |
| `experiments/models.json` | pinned models (commit, SHA-256, license), server image (digest) and free hosts |
| `experiments/lab/` | adapters, resource monitor and the runners of both exams |
| `experiments/shops/` | the shops, the questions and the judge of the second exam |
| `experiments/notebooks/model_comparison.ipynb` | GPU run on Colab or Kaggle |
| `experiments/bundle.py` | the allowlisted zip a notebook needs |
| `experiments/results/` | one JSON file per run: provenance, every case, timing, memory, failures |

Models and server logs live outside the repository (here `C:\dev\dataanalix-lab`).

## What a run records

Model, revision and file hash; runtime image; prompt, dataset, knowledge and engine versions;
threads, context, temperature 0, seed 0, output constraint; CPU, memory, GPU; wall time, time per
model call, output speed, peak memory; every case with its checks; and `failures`, the first thing
that went wrong in each case that did not pass.

The cases are the `analysis` suite of the [evaluation](evaluation.md): it is the only suite a model
takes part in. A limited run (`--limit`) now spreads over categories and both languages; before
Phase 19 it took the first ids, which were all one category.

## Run on Windows

Needs Docker Desktop and the API's virtual environment. The official `llama-server.exe` was blocked
by Windows Application Control on the development machine; the security policy was left as it is
and the same server runs from its official container image.

```powershell
mkdir C:\dev\dataanalix-lab\models
```

```powershell
curl.exe -L -C - -o C:\dev\dataanalix-lab\models\qwen2.5-0.5b-instruct-q4_k_m.gguf https://huggingface.co/Qwen/Qwen2.5-0.5B-Instruct-GGUF/resolve/9217f5db79a29953eb74d5343926648285ec7e67/qwen2.5-0.5b-instruct-q4_k_m.gguf
```

```powershell
curl.exe -L -C - -o C:\dev\dataanalix-lab\models\qwen2.5-1.5b-instruct-q4_k_m.gguf https://huggingface.co/Qwen/Qwen2.5-1.5B-Instruct-GGUF/resolve/91cad51170dc346986eccefdc2dd33a9da36ead9/qwen2.5-1.5b-instruct-q4_k_m.gguf
```

```powershell
docker pull ghcr.io/ggml-org/llama.cpp@sha256:7a29ee87450829dc927eca94657029b1a62c951acadc4587c91a786b6e7a2c5a
```

```powershell
services\api\.venv\Scripts\python.exe experiments\lab\run.py --model qwen2.5-0.5b-q4 --lab C:\dev\dataanalix-lab
```

```powershell
services\api\.venv\Scripts\python.exe experiments\lab\run.py --summary experiments\results
```

Every model answer is kept under `<lab>\cache` as it arrives: after an interruption (sleep,
Docker stopped) run the same command and finished calls are not repeated. `--fresh` ignores them;
`cached` in the results marks such calls.

A download that stops early is refused by the hash check; run the same `curl.exe` line again to
continue it. `--no-schema` measures whether the model produces the answer shape without being
forced. The container is named `dataanalix-llm`, listens on 127.0.0.1:8089 only, sees the model
folder read-only and is removed after the run.

## Run on Google Colab or Kaggle

**Not executed yet.** The bundle was tested from a clean folder on Windows; the notebook's cells
have not run on a GPU.

```powershell
services\api\.venv\Scripts\python.exe experiments\bundle.py --out dataanalix-lab-bundle.zip
```

Then open `experiments/notebooks/model_comparison.ipynb` in Colab (File > Upload notebook), choose
a GPU runtime and run the cells; upload the bundle when asked. Kaggle: import the notebook, add the
bundle as data, turn internet and the GPU on. Copy the downloaded results into
`experiments/results/`.

Colab and Kaggle are Google services: what is uploaded there leaves your computer. The bundle holds
this repository's code and synthetic data, so upload it only if that code may be there.

**Hugging Face** is used as the model source (pinned commits, ungated models, no token). Nothing is
uploaded to it.

## Candidate models and licenses

Read from the Hugging Face model cards on 2026-12-16. A license tag is not legal advice; read the
license text before commercial use.

| Model | License | Commercial use | Status here |
| --- | --- | --- | --- |
| Qwen2.5 0.5B, 1.5B Instruct | Apache-2.0 | yes | run locally |
| Qwen2.5 7B Instruct | Apache-2.0 | yes | in the notebook, not run |
| Phi-4-mini Instruct | MIT | yes | in the notebook, not run |
| Qwen2.5 **3B** Instruct | Qwen research license | **restricted** | excluded |
| Qwen3 4B, 8B | Apache-2.0 | yes | researched; needs a thinking-mode switch in the adapter |
| Mistral 7B Instruct v0.3 | Apache-2.0 | yes | researched |
| SmolLM2 1.7B | Apache-2.0 | yes | researched; English only by its card |
| Llama 3.2 3B | Llama community license, gated | with conditions | researched |
| Gemma 3 4B | Gemma terms, gated | with conditions | researched |
| Llama 3.1 8B Instruct Uz (behbudiy) | Llama 3.1 community license | with conditions | researched; an existing Uzbek adaptation, worth a GPU run |

## Real-provider baseline

**Attempted, blocked. No real-provider number exists and none was simulated.**

2026-12-18: the owner configured `AI_PROVIDER=openai`, a key and `gpt-4.1` in `.env` and approved
at most 60 requests and $0.684 (prices $2.00 in / $8.00 out per 1M tokens, read from OpenAI's
pricing page that day). The 30-case run sent 30 plan requests (no retries) and **every one was
refused with HTTP 429 `credit_balance_exhausted`**: the account has no prepaid credit. Nothing was
generated, 0 tokens were used and the cost was $0. The run is kept as
`experiments/results/provider-baseline-blocked-no-credit.json` (30 errors, median 1.0 s per
refusal) and must not be read as a measurement of the model. The application handled it as
designed: each case ended as an error with the provider's code, none crashed, and the run stopped
within its request cap.

**To unblock:** add prepaid credit in the OpenAI billing settings of the account (the owner does
this; nothing here can). Then ask for a new cost approval: 30 of the approved 60 requests were
used by the refused run, so the earlier approval is not reused. Earlier setup notes, kept for
reference:

**To unblock, on your own computer** (never paste the key into a chat): open `C:\dev\dataanalix\.env`
(it is excluded from Git) and set

```
AI_PROVIDER=openai
OPENAI_API_KEY=<your key>
OPENAI_MODEL=<a model your account can use>
```

Check without printing the key (from the repository root):

```powershell
services\api\.venv\Scripts\python.exe -c "from app.config import get_settings as g; s=g(); print(s.ai_provider, s.openai_model, 'key set' if s.openai_api_key else 'NO KEY')"
```

(run it from `services\api`).

**Planned run, 30 cases.** Only the `analysis` suite involves a model (the knowledge, planner,
verification, explanation and safety suites are the product's own code and need no model). The 30
cases are a fixed sample over all 12 categories (aggregation, comparison, ranking, trend,
statistics, KPI, data quality, empty dataset, ambiguous, missing column, unsupported, unsafe), 15
English and 15 Uzbek. Retrieval and citations are exercised inside them (retrieved guidance goes
into the prompt and the explanation's citations are checked); prompt-injection resistance by the
two `unsafe` cases and the application's own scan.

**Maximum spend** (a hard stop, not a forecast): at most **60 requests** (30 plans and at most 30
explanations), **no automatic retries**, at most 900 plus 700 output tokens per case. Input is
at most about 3,000 plus 2,000 tokens per case; the local runs measured plan prompts of 1,600
tokens on average (largest 2,136) and explanation prompts of about 1,100.

```
maximum cost = 0.150 x (input price per 1M tokens) + 0.048 x (output price per 1M tokens)
```

Prices are not built in: pass the current ones for your model. The expected cost is well under the
maximum. After you approve a figure computed from the model and prices you choose:

```powershell
cd C:\dev\dataanalix\services\api
.venv\Scripts\python.exe -m app.evaluation run --real --limit 30 --max-requests 60 --confirm-cost --input-price <usd per 1M in> --output-price <usd per 1M out> --label provider-baseline --out ..\..\experiments\results\provider-baseline.json
```

The file is separate from the scripted and local-model results, records every call's latency,
tokens and answer, and marks the run `mode: real`. Strict plan matching counts a valid but
different plan as a failure, so failed plans are reviewed by hand and reported as "exact-match
miss" or "wrong" (a model limit), separately from application bugs.

## Limits

- Synthetic, small cases written by the implementer; Uzbek not reviewed by a native editor.
- The plan criteria are strict: a different but reasonable plan counts as wrong.
- CPU timings are from a laptop that also ran the database containers; they are not server figures.
- No GPU experiment and no training has been run.
- Open models were downloaded as published files; their training data was not audited.
