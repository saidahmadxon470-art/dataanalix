"""Every word a report prints, in the three languages of the site, side by side.

`Words` picks one language. Numbers and dates are written by `fmt`, and what depends on a number
("1 week", "5 weeks", "5 недель") by `Words.many`.
"""

LANGUAGES = ("en", "uz", "ru")

TEXTS: dict[str, tuple[str, str, str]] = {
    # --- the report itself ---------------------------------------------------------------------
    "app": ("DATAANALIX", "DATAANALIX", "DATAANALIX"),
    "kind_sales": ("Sales report", "Savdo hisoboti", "Отчёт о продажах"),
    "kind_runs": ("Chosen calculations", "Tanlangan hisob-kitoblar", "Выбранные расчёты"),
    "generated": ("Made on", "Tayyorlangan", "Составлен"),
    "days": ("Days", "Kunlar", "Дни"),
    "whole_file": ("the whole file", "butun fayl", "весь файл"),
    "dataset": ("About the file", "Fayl haqida", "О файле"),
    "file": ("File", "Fayl", "Файл"),
    "version_original": ("As uploaded", "Yuklangan holida", "Как загружен"),
    "version_cleaned": ("Mended copy", "Tuzatilgan nusxa", "Исправленная копия"),
    "version": ("Version", "Holati", "Версия"),
    "sheet": ("Sheet", "Varaq", "Лист"),
    "rows": ("Rows", "Qatorlar", "Строки"),
    "columns": ("Columns", "Ustunlar", "Столбцы"),
    "fingerprint": (
        "Fingerprint of the file (first 12 characters)",
        "Fayl izi (dastlabki 12 belgi)",
        "Отпечаток файла (первые 12 знаков)",
    ),
    "report_id": ("Number of the report", "Hisobot raqami", "Номер отчёта"),
    "columns_used": ("Columns used", "Ishlatilgan ustunlar", "Использованные столбцы"),
    "role_date": ("Date", "Sana", "Дата"),
    "role_amount": ("Amount of the sale", "Savdo summasi", "Сумма продажи"),
    "role_product": ("Product", "Mahsulot", "Товар"),
    "role_category": ("Category", "Toifa", "Категория"),
    "role_location": ("Branch or city", "Filial yoki shahar", "Филиал или город"),
    "role_quantity": ("Quantity", "Soni", "Количество"),
    # --- how far the figures can be trusted ----------------------------------------------------
    "status_verified": ("Checked", "Tekshirildi", "Проверено"),
    "status_partially_verified": (
        "Partly checked",
        "Bir qismi tekshirildi",
        "Проверено частично",
    ),
    "status_unverified": ("Not checked", "Tekshirilmagan", "Не проверено"),
    "status_failed": (
        "Did not pass the check",
        "Tekshiruvdan o'tmadi",
        "Не прошло проверку",
    ),
    "status_error": ("Could not be calculated", "Hisoblab bo'lmadi", "Не удалось посчитать"),
    "status_skipped": ("Left out", "Kiritilmagan", "Не вошло"),
    "trust_verified": (
        "Every figure was calculated twice, in two different ways, and matched. Whether the file "
        "itself is complete and right, only you know.",
        "Har bir son ikki xil yo'l bilan ikki marta hisoblandi va mos keldi. Faylning o'zi to'liq "
        "va to'g'riligini esa faqat siz bilasiz.",
        "Каждое число посчитано дважды, разными способами, и совпало. Полон ли сам файл и нет ли "
        "в нём ошибок, знаете только вы.",
    ),
    "trust_reading": (
        "Every figure was calculated twice and matched, but a part of the file could be read in "
        "more than one way, and the likeliest one was taken. See what to check below.",
        "Har bir son ikki marta hisoblandi va mos keldi, lekin faylning bir qismini turlicha "
        "o'qish mumkin edi va eng ehtimollisi olindi. Nimani tekshirish kerakligi quyida.",
        "Каждое число посчитано дважды и совпало, но часть файла можно было прочитать "
        "по-разному, и взято самое вероятное. Что проверить, написано ниже.",
    ),
    "trust_partially_verified": (
        "Nothing differed, but some figures could not be calculated a second time. They are "
        "marked below.",
        "Hech narsa farq qilmadi, lekin ba'zi sonlarni ikkinchi marta hisoblab bo'lmadi. Ular "
        "quyida belgilangan.",
        "Расхождений нет, но некоторые числа не удалось посчитать второй раз. Они отмечены ниже.",
    ),
    "trust_unverified": (
        "The figures come from your file, but they were not calculated a second time. Do not take "
        "them as confirmed.",
        "Sonlar faylingizdan olindi, lekin ikkinchi marta hisoblab ko'rilmadi. Ularni "
        "tasdiqlangan deb hisoblamang.",
        "Числа взяты из вашего файла, но второй раз не пересчитаны. Не считайте их "
        "подтверждёнными.",
    ),
    "trust_failed": (
        "At least one part did not pass the check, and its figures are not shown. The other parts "
        "say how they were checked.",
        "Kamida bitta bo'lim tekshiruvdan o'tmadi, uning sonlari ko'rsatilmaydi. Boshqa "
        "bo'limlarda qanday tekshirilgani yozilgan.",
        "Хотя бы одна часть не прошла проверку, её числа не показаны. У остальных частей "
        "написано, как они проверены.",
    ),
    "trust_counts": (
        "Parts of the report: {verified} checked, {partially_verified} partly checked, "
        "{unverified} not checked, {failed} did not pass, {errors} not calculated.",
        "Hisobot bo'limlari: {verified} tekshirildi, {partially_verified} qisman tekshirildi, "
        "{unverified} tekshirilmagan, {failed} o'tmadi, {errors} hisoblanmadi.",
        "Части отчёта: проверено {verified}, частично {partially_verified}, не проверено "
        "{unverified}, не прошло {failed}, не посчитано {errors}.",
    ),
    "withheld": (
        "These figures did not pass the check, so they are not shown.",
        "Bu sonlar tekshiruvdan o'tmadi, shuning uchun ko'rsatilmaydi.",
        "Эти числа не прошли проверку, поэтому не показаны.",
    ),
    "not_calculated": (
        "This part could not be calculated: {reason}.",
        "Bu bo'limni hisoblab bo'lmadi: {reason}.",
        "Эту часть не удалось посчитать: {reason}.",
    ),
    "skipped": (
        "This part was left out: {reason}.",
        "Bu bo'lim kiritilmadi: {reason}.",
        "Эта часть не вошла: {reason}.",
    ),
    "unverified_note": (
        "These figures were not calculated a second time ({reason}). Do not take them as "
        "confirmed.",
        "Bu sonlar ikkinchi marta hisoblab ko'rilmagan ({reason}). Ularni tasdiqlanmagan deb "
        "hisoblang.",
        "Эти числа не пересчитаны второй раз ({reason}). Не считайте их подтверждёнными.",
    ),
    "partial_note": (
        "Some of these figures could not be calculated a second time ({reason}).",
        "Bu yerdagi ba'zi sonlarni ikkinchi marta hisoblab bo'lmadi ({reason}).",
        "Некоторые из этих чисел не удалось посчитать второй раз ({reason}).",
    ),
    "guessed_note": (
        "Calculated twice and matched, but a part of the file was read by a guess. See “How the "
        "file was read”.",
        "Ikki marta hisoblandi va mos keldi, lekin faylning bir qismi taxmin bilan o'qilgan. "
        "“Fayl qanday o'qildi” qismiga qarang.",
        "Посчитано дважды и совпало, но часть файла прочитана по догадке. Смотрите «Как "
        "прочитан файл».",
    ),
    # --- how the file was read -----------------------------------------------------------------
    "reading_title": ("How the file was read", "Fayl qanday o'qildi", "Как прочитан файл"),
    "reading_check": ("Please check", "Tekshiring", "Проверьте"),
    "reading_confirmed": (
        "The person who made this report looked at this and confirmed it.",
        "Hisobotni yaratgan odam buni ko'rib chiqdi va tasdiqladi.",
        "Тот, кто делал отчёт, посмотрел это и подтвердил.",
    ),
    "n_number": (
        "Numbers in “{name}”: {written} was read as {read}.",
        "“{name}” ustunidagi sonlar: {written} yozuvi {read} deb o'qildi.",
        "Числа в «{name}»: {written} прочитано как {read}.",
    ),
    "n_number_unsure": (
        "Numbers in “{name}”: {written} was read as {read}, but it could mean another number.",
        "“{name}” ustunidagi sonlar: {written} yozuvi {read} deb o'qildi, lekin u boshqa sonni "
        "bildirishi ham mumkin.",
        "Числа в «{name}»: {written} прочитано как {read}, но это может быть и другое число.",
    ),
    "n_date": (
        "Dates in “{name}”: {written} was read as {read} (day, month, year).",
        "“{name}” ustunidagi sanalar: {written} yozuvi {read} deb o'qildi (kun, oy, yil).",
        "Даты в «{name}»: {written} прочитано как {read} (день, месяц, год).",
    ),
    "n_date_unsure": (
        "Dates in “{name}”: {written} was read as {read} (day, month, year), but the month may "
        "come first.",
        "“{name}” ustunidagi sanalar: {written} yozuvi {read} deb o'qildi (kun, oy, yil), lekin "
        "oy oldin yozilgan bo'lishi ham mumkin.",
        "Даты в «{name}»: {written} прочитано как {read} (день, месяц, год), но, возможно, "
        "первым записан месяц.",
    ),
    "n_moment": (
        "Times in “{name}” are told in Tashkent time: {written} was read as {read} (day, month, "
        "year).",
        "“{name}” ustunidagi vaqtlar Toshkent vaqti bilan olindi: {written} yozuvi {read} deb "
        "o'qildi (kun, oy, yil).",
        "Время в «{name}» показано по Ташкенту: {written} прочитано как {read} (день, месяц, год).",
    ),
    "n_unclear": (
        "“{name}” was left as text, because {written} can be two different numbers.",
        "“{name}” ustuni matn deb qoldirildi, chunki {written} yozuvi ikki xil sonni bildirishi "
        "mumkin.",
        "«{name}» оставлен текстом: {written} может означать два разных числа.",
    ),
    "n_not_number": (
        "“{name}” has entries that are not numbers, such as “{written}”. They are not counted.",
        "“{name}” ustunida son o'rnida so'z yozilgan joylar bor, masalan “{written}”. Ular hisobga "
        "kirmagan.",
        "В «{name}» местами вместо числа написано слово, например «{written}». Такие записи не "
        "учтены.",
    ),
    "n_not_number_many": (  # reports made before this was counted have the sentence above
        "Rows with a word instead of a number in “{name}”: {count}, such as “{written}”. They are "
        "not counted.",
        "{count} ta qatorda “{name}” o'rnida so'z yozilgan, masalan “{written}”. Ular hisobga "
        "kirmagan.",
        "Строк, где в «{name}» вместо числа написано слово: {count}, например «{written}». Они не "
        "учтены.",
    ),
    "n_spelling": (
        "In “{name}”, “{written}” and “{read}” were counted as one: names that differ only in "
        "capitals or spaces are the same name.",
        "“{name}” ustunida “{written}” va “{read}” bitta nom deb olindi: faqat katta-kichik harfi "
        "yoki bo'sh joyi boshqacha yozilgan nomlar birga hisoblandi.",
        "В «{name}» записи «{written}» и «{read}» посчитаны как одно название: разница только в "
        "больших буквах или пробелах не учитывается.",
    ),
    "n_carried": (
        "“{name}” is written only on the first row of each day, so the empty cells under it took "
        "the date above: {count}.",
        "“{name}” faqat har kunning birinchi qatorida yozilgan, shuning uchun tagidagi {count} ta "
        "bo'sh katakka tepasidagi sana olindi.",
        "«{name}» указана только в первой строке каждого дня, поэтому пустые ячейки под ней "
        "получили дату сверху: {count}.",
    ),
    "n_title": (
        "Lines above the table that were left out: {count}.",
        "Jadval ustidagi {count} ta qator olinmadi.",
        "Над таблицей пропущено строк: {count}.",
    ),
    "n_totals": (
        "Total rows and what is written under them were left out, so that nothing is added up "
        "twice: {count}. The first one: {written}.",
        "Jami qatorlari va ularning ostidagi yozuvlar olinmadi, aks holda savdo ikki marta "
        "qo'shilardi: {count} ta. Birinchisi: {written}.",
        "Итоговые строки и то, что под ними, не взяты, чтобы ничего не посчиталось дважды: "
        "{count}. Первая: {written}.",
    ),
    "n_totals_unsure": (
        "Total rows were left out: {count}. The first one: {written}. A total written in the file "
        "differs from the sum of its rows.",
        "Jami qatorlari olinmadi: {count} ta. Birinchisi: {written}. Faylda yozilgan jami o'z "
        "qatorlarining yig'indisiga teng emas.",
        "Итоговые строки не взяты: {count}. Первая: {written}. Итог, записанный в файле, не "
        "равен сумме его строк.",
    ),
    "n_maybe_total": (
        "Rows that look like totals but were counted as sales: {count}. The first one is row "
        "{row}: {written}.",
        "Jami qatoriga o'xshagan, lekin savdo deb hisoblangan qatorlar: {count} ta. Birinchisi "
        "{row}-qator: {written}.",
        "Похожи на итоги, но посчитаны как продажи: {count}. Первая из них — строка {row}: "
        "{written}.",
    ),
    "n_joined": (
        "Sheets with the same columns were put together: {names}.",
        "Ustunlari bir xil varaqlar birlashtirildi: {names}.",
        "Листы с одинаковыми столбцами собраны вместе: {names}.",
    ),
    "n_multiplied": (
        "The file has no column for the amount of a sale, so it was calculated: {names}. "
        "Discounts are not counted.",
        "Faylda savdo summasi ustuni yo'q, shuning uchun u hisoblab chiqildi: {names}. "
        "Chegirmalar hisobga olinmagan.",
        "В файле нет суммы продажи, поэтому она посчитана: {names}. Скидки не учтены.",
    ),
    "n_unfolded": (
        "The days or months of this table stand side by side. Its {count} columns, {written} to "
        "{read}, were read one under another.",
        "Bu jadvalda kunlar yoki oylar yonma-yon turibdi. {count} ta ustun, {written} dan {read} "
        "gacha, ostma-ost qilib o'qildi.",
        "Дни или месяцы в этой таблице стоят рядом. Столбцы ({count}), с {written} по {read}, "
        "прочитаны один под другим.",
    ),
    "n_unfolded_unsure": (
        "The days or months of this table stand side by side, and their dates are not written in "
        "full. They were taken for {written} to {read}.",
        "Bu jadvalda kunlar yoki oylar yonma-yon turibdi, lekin sanasi to'liq yozilmagan. "
        "{written} dan {read} gacha deb olindi.",
        "Дни или месяцы в этой таблице стоят рядом, но даты написаны не полностью. Принято: с "
        "{written} по {read}.",
    ),
    "n_taken_as": (
        "The file does not say what the numbers under the days are. They were taken for “{name}”.",
        "Kunlar ostidagi sonlar nima ekani faylda yozilmagan. Ular “{name}” deb olindi.",
        "В файле не написано, что за числа стоят под днями. Они приняты за «{name}».",
    ),
    "n_repeated": (
        "Rows that repeat the goods above in money: {count}. They were not counted twice.",
        "{count} ta qator yuqoridagi mollarning o'zi, faqat pulda yozilgan. Ular ikki marta "
        "sanalmadi.",
        "Строк, которые повторяют товары выше, но в деньгах: {count}. Дважды они не посчитаны.",
    ),
    "n_skipped": (
        "Cells under the days with a word instead of a number: {count}, such as “{written}”. They "
        "are not counted.",
        "Kunlar ostidagi {count} ta katakda son o'rnida so'z yozilgan, masalan “{written}”. Ular "
        "hisobga kirmagan.",
        "Ячеек под днями, где вместо числа написано слово: {count}, например «{written}». Они не "
        "учтены.",
    ),
    "n_chosen": (
        "{role}: the column “{name}” was taken, but another one may fit too.",
        "{role}: “{name}” ustuni olindi, lekin boshqasi ham to'g'ri kelishi mumkin.",
        "{role}: взят столбец «{name}», но может подойти и другой.",
    ),
    "n_sheet": (
        "Only the sheet “{name}” is in this report. Not included: {names}.",
        "Bu hisobotda faqat “{name}” varag'i bor. Kirmagan varaqlar: {names}.",
        "В отчёт входит только лист «{name}». Не входят: {names}.",
    ),
    "n_sheet_unsure": (
        "The sheet “{name}” was taken for the report. Not included: {names}.",
        "Hisobot uchun “{name}” varag'i olindi. Kirmagan varaqlar: {names}.",
        "Для отчёта взят лист «{name}». Не входят: {names}.",
    ),
    # --- in short ------------------------------------------------------------------------------
    "key_findings": ("In short", "Qisqasi", "Коротко"),
    "more_findings": ("What else is worth knowing", "Yana nimani bilish kerak", "Что ещё важно"),
    "findings_note": (
        "Written by fixed rules from the checked figures. No AI took part.",
        "Tekshirilgan sonlardan qat'iy qoidalar bilan yozilgan. AI ishtirok etmagan.",
        "Написано по твёрдым правилам из проверенных чисел. ИИ не участвовал.",
    ),
    "no_findings": (
        "No conclusions could be drawn from checked figures.",
        "Tekshirilgan sonlardan xulosa chiqarib bo'lmadi.",
        "Из проверенных чисел нельзя сделать выводов.",
    ),
    "f_total": (
        "Sales came to {total}: {rows}, {mean} each on average.",
        "Jami savdo {total}: {rows}, har biri o'rtacha {mean}.",
        "Всего продано на {total}: {rows}, в среднем по {mean}.",
    ),
    "f_sum": ("Sales came to {total}.", "Jami savdo {total}.", "Всего продано на {total}."),
    "f_more": (
        "That is {percent} more than the time before ({before}), which brought {value}.",
        "Bu avvalgi davrdan ({before}) {percent} ko'p: o'shanda {value} edi.",
        "Это на {percent} больше, чем за прошлый срок ({before}): тогда было {value}.",
    ),
    "f_less": (
        "That is {percent} less than the time before ({before}), which brought {value}.",
        "Bu avvalgi davrdan ({before}) {percent} kam: o'shanda {value} edi.",
        "Это на {percent} меньше, чем за прошлый срок ({before}): тогда было {value}.",
    ),
    "f_as_before": (
        "That is about as much as the time before ({before}), which brought {value}.",
        "Bu avvalgi davr ({before}) bilan deyarli bir xil: o'shanda {value} edi.",
        "Это почти столько же, сколько за прошлый срок ({before}): тогда было {value}.",
    ),
    "f_average_day": (
        "A day brings {value} on average. Days that have sales: {count}.",
        "Kuniga o'rtacha {value} savdo bo'ladi. Savdo yozilgan kunlar: {count}.",
        "В среднем за день продаётся на {value}. Дней с продажами: {count}.",
    ),
    "f_best_period_day": (
        "The best day: {label}, with {value}.",
        "Eng yaxshi kun: {label}, savdo {value}.",
        "Лучший день: {label}, продано на {value}.",
    ),
    "f_best_period_week": (
        "The best week: {label}, with {value}.",
        "Eng yaxshi hafta: {label}, savdo {value}.",
        "Лучшая неделя: {label}, продано на {value}.",
    ),
    "f_best_period_month": (
        "The best month: {label}, with {value}.",
        "Eng yaxshi oy: {label}, savdo {value}.",
        "Лучший месяц: {label}, продано на {value}.",
    ),
    "f_best_period_quarter": (
        "The best quarter: {label}, with {value}.",
        "Eng yaxshi chorak: {label}, savdo {value}.",
        "Лучший квартал: {label}, продано на {value}.",
    ),
    "f_worst_period_day": (
        "The weakest day: {label}, with {value}.",
        "Eng sust kun: {label}, savdo {value}.",
        "Самый слабый день: {label}, продано на {value}.",
    ),
    "f_worst_period_week": (
        "The weakest week: {label}, with {value}.",
        "Eng sust hafta: {label}, savdo {value}.",
        "Самая слабая неделя: {label}, продано на {value}.",
    ),
    "f_worst_period_month": (
        "The weakest month: {label}, with {value}.",
        "Eng sust oy: {label}, savdo {value}.",
        "Самый слабый месяц: {label}, продано на {value}.",
    ),
    "f_worst_period_quarter": (
        "The weakest quarter: {label}, with {value}.",
        "Eng sust chorak: {label}, savdo {value}.",
        "Самый слабый квартал: {label}, продано на {value}.",
    ),
    "f_trend_up": (
        "Sales are growing: the last {periods} brought {percent} more than the same time before.",
        "Savdo o'syapti: so'nggi {periods} davomida undan oldingi shuncha vaqtga nisbatan "
        "{percent} ko'p.",
        "Продажи растут: за последние {periods} на {percent} больше, чем за столько же до этого.",
    ),
    "f_trend_down": (
        "Sales are falling: the last {periods} brought {percent} less than the same time before.",
        "Savdo tushyapti: so'nggi {periods} davomida undan oldingi shuncha vaqtga nisbatan "
        "{percent} kam.",
        "Продажи падают: за последние {periods} на {percent} меньше, чем за столько же до этого.",
    ),
    "f_trend_same": (
        "Sales are steady: the last {periods} differ from the same time before by {percent}.",
        "Savdo bir tekis: so'nggi {periods} undan oldingi shuncha vaqtdan {percent} farq qiladi.",
        "Продажи ровные: последние {periods} отличаются от такого же срока до этого на {percent}.",
    ),
    "f_trend_maybe_up": (
        "The last {periods} brought {percent} more than the same time before. Sales in this file "
        "often change that much, so it may be chance.",
        "So'nggi {periods} undan oldingi shuncha vaqtdan {percent} ko'p savdo berdi. Bu faylda "
        "bunday farq tez-tez uchraydi, shuning uchun tasodif bo'lishi mumkin.",
        "Последние {periods} принесли на {percent} больше, чем такой же срок до этого. В этом "
        "файле так бывает часто, поэтому это может быть случайностью.",
    ),
    "f_trend_maybe_down": (
        "The last {periods} brought {percent} less than the same time before. Sales in this file "
        "often change that much, so it may be chance.",
        "So'nggi {periods} undan oldingi shuncha vaqtdan {percent} kam savdo berdi. Bu faylda "
        "bunday farq tez-tez uchraydi, shuning uchun tasodif bo'lishi mumkin.",
        "Последние {periods} принесли на {percent} меньше, чем такой же срок до этого. В этом "
        "файле так бывает часто, поэтому это может быть случайностью.",
    ),
    "f_top_item_products": (
        "The best seller is {label}: {value}, or {share} of all sales.",
        "Mahsulotlar ichida birinchi: {label}. Savdosi {value}, bu jami savdoning {share} qismi.",
        "Лидер продаж — {label}: {value}, это {share} всех продаж.",
    ),
    "f_top_item_categories": (
        "The largest category is {label}: {value}, or {share} of all sales.",
        "Eng katta toifa: {label}. Savdosi {value}, bu jami savdoning {share} qismi.",
        "Самая большая категория — {label}: {value}, это {share} всех продаж.",
    ),
    "f_top_item_locations": (
        "Most is sold in {label}: {value}, or {share} of all sales.",
        "Eng ko'p savdo qiladigan joy: {label}. Savdosi {value}, bu jami savdoning {share} qismi.",
        "Больше всего продаёт {label}: {value}, это {share} всех продаж.",
    ),
    "f_top3_products": (
        "The three best sellers bring {share} of all sales.",
        "Eng yaxshi sotiladigan uchta mahsulot jami savdoning {share} qismini beradi.",
        "Три самых продаваемых товара дают {share} всех продаж.",
    ),
    "f_top3_categories": (
        "The three largest categories bring {share} of all sales.",
        "Eng katta uchta toifa jami savdoning {share} qismini beradi.",
        "Три самые большие категории дают {share} всех продаж.",
    ),
    "f_duplicates": (
        "Rows that repeat another one: {count} ({percent}). Check that no sale is counted twice.",
        "Takroriy qatorlar: {count} ta ({percent}). Savdo ikki marta yozilib qolmaganini "
        "tekshiring.",
        "Повторяющихся строк: {count} ({percent}). Проверьте, что ни одна продажа не записана "
        "дважды.",
    ),
    "f_same_rows": (
        "Rows that are exactly like another one: {count} ({percent}). This is natural when the "
        "same product is sold several times in a day.",
        "Boshqa bir qator bilan aynan bir xil qatorlar: {count} ta ({percent}). Bir xil mahsulot "
        "bir kunda bir necha marta sotilsa, bu tabiiy.",
        "Строк, полностью одинаковых с другой: {count} ({percent}). Это нормально, если один "
        "товар продаётся несколько раз за день.",
    ),
    "f_missing": (
        "Rows without an amount: {count}. They are not in the total.",
        "Summasi yozilmagan qatorlar: {count} ta. Ular jamiga kirmagan.",
        "Строк без суммы: {count}. В итог они не вошли.",
    ),
    # --- the text written by the AI ------------------------------------------------------------
    "ai_title": ("Written by the AI", "AI yozgan xulosa", "Вывод ИИ"),
    "ai_note": (
        "An AI model wrote this from the figures of the report. Each number in it is among them, "
        "but its conclusions were not checked.",
        "Buni AI hisobotdagi sonlardan yozgan. Undagi har bir son hisobotda bor, lekin xulosalari "
        "tekshirilmagan.",
        "Это написал ИИ по числам отчёта. Каждое число в тексте есть в отчёте, но сами выводы не "
        "проверены.",
    ),
    "ai_summary": ("In general", "Umuman", "В целом"),
    "ai_recommendations": ("What could be done", "Nima qilsa bo'ladi", "Что можно сделать"),
    "ai_caveats": ("What to be careful with", "Nimaga ehtiyot bo'lish kerak", "С чем осторожнее"),
    "ai_off": ("Not asked for.", "So'ralmagan.", "Не запрашивался."),
    "ai_unavailable": (
        "The AI could not write its text. The report is complete without it.",
        "AI xulosasini yozib bo'lmadi. Hisobot usiz ham to'liq.",
        "ИИ не смог написать вывод. Отчёт полон и без него.",
    ),
    "ai_withheld": (
        "The text of the AI mentioned numbers that are not in the results, so it was left out.",
        "AI matnida natijalarda yo'q sonlar bor edi, shuning uchun qo'shilmadi.",
        "В тексте ИИ были числа, которых нет в результатах, поэтому он не добавлен.",
    ),
    "ai_disabled": (
        "AI text is turned off here.",
        "Bu yerda AI matni o'chirilgan.",
        "Текст ИИ здесь выключен.",
    ),
    # --- how it was made -----------------------------------------------------------------------
    "methods": ("How it was calculated", "Qanday hisoblandi", "Как это посчитано"),
    "method_operation": ("Part of the report", "Hisobot bo'limi", "Часть отчёта"),
    "method_columns": ("Columns", "Ustunlar", "Столбцы"),
    "method_rows": ("Rows used", "Ishlatilgan qatorlar", "Использовано строк"),
    "method_status": ("Check", "Tekshiruv", "Проверка"),
    "method_run": ("Number of the calculation", "Hisob raqami", "Номер расчёта"),
    "method_text": (
        "The figures were calculated from your file by a program, without any AI. Then a separate "
        "program read the file again, calculated them a second time in its own way and compared.",
        "Sonlarni faylingizdan dastur hisobladi, AI ishtirok etmagan. Keyin alohida dastur faylni "
        "qayta o'qib, ularni o'z yo'li bilan ikkinchi marta hisobladi va solishtirdi.",
        "Числа посчитала по вашему файлу программа, без ИИ. Затем отдельная программа прочитала "
        "файл заново, посчитала их второй раз своим способом и сравнила.",
    ),
    "limitations": ("What to keep in mind", "Nimani hisobga olish kerak", "Что стоит учесть"),
    "privacy": (
        "The report holds totals and names only. The rows of your file are not in it.",
        "Hisobotda faqat jami sonlar va nomlar bor. Faylingiz qatorlari yo'q.",
        "В отчёте только итоги и названия. Строк вашего файла в нём нет.",
    ),
    "page": ("Page {n} of {total}", "{n}-sahifa, jami {total}", "Страница {n} из {total}"),
    "each_in_excel": (
        "The table with every figure is in the Excel file.",
        "Har bir son yozilgan jadval Excel faylida.",
        "Таблица со всеми числами в файле Excel.",
    ),
    "all_in_excel": (
        "Shown: {shown} of {total}. The full list is in the Excel file.",
        "{total} tadan {shown} tasi ko'rsatilgan. To'liq ro'yxat Excel faylida.",
        "Показано {shown} из {total}. Полный список в файле Excel.",
    ),
    "l_columns_guessed": (
        "The columns were chosen by their names and numbers. If one is wrong, make the report "
        "again with other columns.",
        "Ustunlar nomi va ichidagi sonlarga qarab tanlandi. Biri noto'g'ri bo'lsa, boshqa "
        "ustunlar bilan hisobotni qayta yarating.",
        "Столбцы выбраны по названиям и числам. Если что-то не так, сделайте отчёт заново с "
        "другими столбцами.",
    ),
    "l_no_amount": (
        "No column with amounts was found.",
        "Summa ustuni topilmadi.",
        "Столбец с суммами не найден.",
    ),
    "l_no_date": (
        "No date column was found, so there is no chart over time.",
        "Sana ustuni topilmadi, shuning uchun vaqt bo'yicha grafik yo'q.",
        "Столбец с датой не найден, поэтому графика по времени нет.",
    ),
    "l_amount_is_price": (
        "The column used for the amount looks like the price of one item, so the totals are sums "
        "of prices, not of sales.",
        "Summa sifatida olingan ustun bitta mahsulot narxiga o'xshaydi, shuning uchun jami sonlar "
        "savdo emas, narxlar yig'indisi.",
        "Столбец, взятый как сумма, похож на цену за штуку, поэтому итоги — это сумма цен, а не "
        "продаж.",
    ),
    "l_section_cap": (
        "Tables show up to {rows} rows. The Excel file has more.",
        "Jadvallarda {rows} tagacha qator ko'rsatiladi. Excel faylida ko'proq.",
        "В таблицах показано до {rows} строк. В файле Excel больше.",
    ),
    "l_partial_edge": (  # in reports made before the one below was there
        "The first or the last week or month may be covered only in part. It is in the chart, but "
        "it was not used to find the weakest one or a change.",
        "Birinchi yoki oxirgi hafta yoxud oy to'liq bo'lmasligi mumkin. U grafikda bor, lekin eng "
        "sust davr va o'zgarishni topishda ishlatilmadi.",
        "Первая или последняя неделя или месяц могут быть неполными. На графике они есть, но при "
        "поиске слабого срока и изменений не учитывались.",
    ),
    "l_cut_edge": (
        "The file does not have all of the first or of the last week or month. It is in the chart, "
        "but it was not used to find the weakest one or a change.",
        "Birinchi yoki oxirgi hafta yoxud oy faylda to'liq emas. U grafikda bor, lekin eng sust "
        "davr va o'zgarishni topishda ishlatilmadi.",
        "Первая или последняя неделя или месяц есть в файле не полностью. На графике они "
        "показаны, но при поиске слабого срока и изменений не учитывались.",
    ),
    "l_ai_numbers": (
        "The numbers in the text of the AI were compared with the results. Its conclusions were "
        "not checked.",
        "AI matnidagi sonlar natijalar bilan solishtirilgan. Xulosalari tekshirilmagan.",
        "Числа в тексте ИИ сверены с результатами. Его выводы не проверены.",
    ),
    "l_currency": (
        "Amounts are written as in the file, without a currency.",
        "Summalar fayldagidek, valyutasiz yozilgan.",
        "Суммы записаны как в файле, без валюты.",
    ),
    "l_no_profile": (
        "The file was not examined for repeated rows.",
        "Faylda takroriy qatorlar bor-yo'qligi ko'rilmadi.",
        "Повторяющиеся строки в файле не проверялись.",
    ),
    # --- tables and charts ---------------------------------------------------------------------
    "s_overview": ("Sales in figures", "Savdo raqamlarda", "Продажи в числах"),
    "s_before": (
        "Compared with the time before",
        "Avvalgi davr bilan solishtirish",
        "Сравнение с прошлым сроком",
    ),
    "s_quantity": ("Quantity sold", "Sotilgan miqdor", "Продано штук"),
    "s_trend": ("Sales over time", "Vaqt bo'yicha savdo", "Продажи по времени"),
    "s_daily": ("An average day", "O'rtacha kun", "Средний день"),
    "s_products": ("Products", "Mahsulotlar", "Товары"),
    "s_categories": ("Categories", "Toifalar", "Категории"),
    "s_locations": ("Branches or cities", "Filiallar yoki shaharlar", "Филиалы или города"),
    "s_quality": ("Repeated rows", "Takroriy qatorlar", "Повторяющиеся строки"),
    "s_run": ("Calculation", "Hisob", "Расчёт"),
    "op_summary": ("Totals and averages", "Jami va o'rtacha", "Итоги и средние"),
    "op_frequency": (
        "How often each value occurs",
        "Qaysi qiymat necha marta uchraydi",
        "Как часто встречается значение",
    ),
    "op_aggregate": ("Totals by group", "Guruhlar bo'yicha jami", "Итоги по группам"),
    "op_ranking": ("The highest and the lowest", "Eng ko'p va eng kam", "Самые большие и малые"),
    "op_compare": ("Comparison", "Solishtirish", "Сравнение"),
    "op_trend": ("Change over time", "Vaqt bo'yicha o'zgarish", "Изменение во времени"),
    "op_correlation": (
        "Relation of two columns",
        "Ikki ustun bog'liqligi",
        "Связь двух столбцов",
    ),
    "op_distribution": (
        "How values are spread",
        "Qiymatlar taqsimoti",
        "Распределение значений",
    ),
    "op_ratio": ("Share of rows", "Qatorlar ulushi", "Доля строк"),
    "op_crosstab": ("Two columns crossed", "Ikki ustun kesishmasi", "Пересечение двух столбцов"),
    "op_outliers": ("Unusual values", "Odatdan tashqari qiymatlar", "Необычные значения"),
    "op_profile": ("Repeated rows", "Takroriy qatorlar", "Повторяющиеся строки"),
    "op_rows": ("Chosen rows", "Tanlangan qatorlar", "Выбранные строки"),
    "top": ("Sold most", "Eng ko'p sotilgan", "Продаются лучше всего"),
    "bottom": ("Sold least", "Eng kam sotilgan", "Продаются хуже всего"),
    "highest": ("The highest", "Eng yuqori", "Самые большие"),
    "lowest": ("The lowest", "Eng past", "Самые малые"),
    "share": ("Share", "Ulushi", "Доля"),
    "value": ("Value", "Qiymat", "Значение"),
    "label": ("Name", "Nomi", "Название"),
    "column": ("Column", "Ustun", "Столбец"),
    "count": ("How many", "Nechta", "Сколько"),
    "missing": ("Empty", "Bo'sh", "Пусто"),
    "total": ("Total", "Jami", "Итого"),
    "mean": ("Average", "O'rtacha", "Среднее"),
    "median": ("Median", "Mediana", "Медиана"),
    "min": ("Smallest", "Eng kichik", "Минимум"),
    "max": ("Largest", "Eng katta", "Максимум"),
    "period_day": ("Day", "Kun", "День"),
    "period_week": ("Week", "Hafta", "Неделя"),
    "period_month": ("Month", "Oy", "Месяц"),
    "period_quarter": ("Quarter", "Chorak", "Квартал"),
    "period_year": ("Year", "Yil", "Год"),
    "sales": ("Sales", "Savdo", "Продажи"),
    "rows_in_period": ("Rows", "Qatorlar", "Строк"),
    "change_percent": ("Change", "O'zgarish", "Изменение"),
    "first": ("First", "Birinchi", "Первое"),
    "second": ("Second", "Ikkinchi", "Второе"),
    "difference": ("Difference", "Farq", "Разница"),
    "ratio": ("Ratio", "Nisbat", "Отношение"),
    "distinct": ("Different values", "Turli qiymatlar", "Разных значений"),
    "correlation": ("Relation (-1 to 1)", "Bog'liqlik (-1 dan 1 gacha)", "Связь (от -1 до 1)"),
    "pairs": ("Columns", "Ustunlar", "Столбцы"),
    "pair_rows": ("Rows used", "Ishlatilgan qatorlar", "Использовано строк"),
    "std_dev": ("Standard deviation", "Standart og'ish", "Стандартное отклонение"),
    "from": ("From", "Dan", "От"),
    "to": ("To", "Gacha", "До"),
    "below": (
        "{share} of the values are below",
        "Qiymatlarning {share} shundan past",
        "{share} значений ниже",
    ),
    "histogram": ("How values are spread", "Qiymatlar taqsimoti", "Распределение значений"),
    "of_column": ("{column}: {fn}", "{column}: {fn}", "{column}: {fn}"),
    "fn_count": ("how many", "nechta", "сколько"),
    "fn_unique": ("different ones", "turlicha", "разных"),
    "fn_sum": ("total", "jami", "итого"),
    "fn_mean": ("average", "o'rtacha", "среднее"),
    "fn_median": ("median", "mediana", "медиана"),
    "fn_min": ("smallest", "eng kichik", "наименьшее"),
    "fn_max": ("largest", "eng katta", "наибольшее"),
    "fn_variance": ("variance", "dispersiya", "дисперсия"),
    "fn_std_dev": ("standard deviation", "standart og'ish", "стандартное отклонение"),
    "records": ("Rows", "Qatorlar", "Строк"),
    "thousand": ("K", "ming", "тыс."),
    "million": ("M", "mln", "млн"),
    "billion": ("B", "mlrd", "млрд"),
    "average_day": (
        "Sales on an average day",
        "Kuniga o'rtacha savdo",
        "Продажи в среднем за день",
    ),
    "days_with_sales": ("Days that have sales", "Savdo yozilgan kunlar", "Дней с продажами"),
    "now": ("This report", "Shu hisobot", "Этот отчёт"),
    "before": ("The time before", "Avvalgi davr", "Прошлый срок"),
    "than_before": (
        "{percent} against the time before",
        "avvalgi davrga nisbatan {percent}",
        "{percent} к прошлому сроку",
    ),
    "each": ("{value} each on average", "har biri o'rtacha {value}", "в среднем по {value}"),
    "q_rows": ("Rows in the sheet", "Varaqdagi qatorlar", "Строк на листе"),
    "q_duplicates": ("Repeated rows", "Takroriy qatorlar", "Повторяющихся строк"),
    "q_duplicates_percent": (
        "Share of repeated rows",
        "Takroriy qatorlar ulushi",
        "Доля повторяющихся строк",
    ),
    # --- why something is missing or not certain -----------------------------------------------
    "r_mismatch": (
        "the second calculation gave another figure",
        "ikkinchi hisob boshqa son berdi",
        "второй расчёт дал другое число",
    ),
    "r_too_large": (
        "the file is too large to calculate a second time",
        "fayl ikkinchi marta hisoblash uchun juda katta",
        "файл слишком большой для второго расчёта",
    ),
    "r_busy": (
        "the checking program was busy",
        "tekshiruvchi dastur band edi",
        "программа проверки была занята",
    ),
    "r_timeout": (
        "the second calculation took too long",
        "ikkinchi hisob juda uzoq davom etdi",
        "второй расчёт занял слишком много времени",
    ),
    "r_unsupported_operation": (
        "there is no second calculation for this kind yet",
        "bunday hisob uchun hali ikkinchi hisob yo'q",
        "для такого расчёта пока нет второго способа",
    ),
    "r_run_not_recorded": (
        "the calculation was not kept in the log",
        "hisob jurnalda saqlanmagan",
        "расчёт не сохранён в журнале",
    ),
    "r_file_not_ready": (
        "the file was not ready",
        "fayl tayyor emas edi",
        "файл не был готов",
    ),
    "r_verification_error": (
        "the check could not be finished",
        "tekshiruvni tugatib bo'lmadi",
        "проверку не удалось завершить",
    ),
    "r_precision_limited": (
        "such large numbers cannot be compared exactly",
        "bunday katta sonlarni aniq solishtirib bo'lmaydi",
        "такие большие числа нельзя сравнить точно",
    ),
    "r_dataset_changed": (
        "the file is not the one it was calculated from",
        "fayl hisoblangan fayl emas",
        "это не тот файл, по которому считали",
    ),
    "r_reading": (
        "a part of the file was read by a guess",
        "faylning bir qismi taxmin bilan o'qilgan",
        "часть файла прочитана по догадке",
    ),
    "r_other": (
        "the check gave no answer",
        "tekshiruv javob bermadi",
        "проверка не дала ответа",
    ),
    "r_analysis_wrong_type": (
        "the column has no values of the needed kind",
        "ustunda kerakli turdagi qiymatlar yo'q",
        "в столбце нет значений нужного вида",
    ),
    "r_analysis_too_many_groups": (
        "there are too many different values to list",
        "turli qiymatlar ro'yxatga sig'maydigan darajada ko'p",
        "слишком много разных значений для списка",
    ),
    "r_analysis_too_large": (
        "the file is too large for this calculation",
        "fayl bu hisob uchun juda katta",
        "файл слишком большой для этого расчёта",
    ),
    "r_analysis_timeout": (
        "the calculation took too long",
        "hisob juda uzoq davom etdi",
        "расчёт занял слишком много времени",
    ),
    "r_analysis_busy": ("the server was busy", "server band edi", "сервер был занят"),
    "r_analysis_bad_column": (
        "the column was not found",
        "ustun topilmadi",
        "столбец не найден",
    ),
    "r_analysis_failed": (
        "the calculation could not be finished",
        "hisobni tugatib bo'lmadi",
        "расчёт не удалось завершить",
    ),
    "r_report_time_limit": (
        "there was no time left for it",
        "unga vaqt yetmadi",
        "на неё не хватило времени",
    ),
    "r_profile_missing": (
        "the file was not examined for it",
        "fayl bu jihatdan ko'rilmagan",
        "файл на это не проверялся",
    ),
    "r_no_rows": (
        "there are no rows for it",
        "unga mos qator yo'q",
        "для неё нет строк",
    ),
    "r_not_found": (
        "the calculation is no longer in the log",
        "hisob endi jurnalda yo'q",
        "расчёта больше нет в журнале",
    ),
    "w_missing_excluded": (
        "empty cells left out: {count}",
        "bo'sh kataklar hisobga olinmadi: {count} ta",
        "пустые ячейки не учтены: {count}",
    ),
    "w_invalid_excluded": (
        "cells that could not be read left out: {count}",
        "o'qib bo'lmagan kataklar hisobga olinmadi: {count} ta",
        "нечитаемые ячейки не учтены: {count}",
    ),
    "w_periods_without_rows": (
        "times without any rows, counted as zero: {count}",
        "yozuvi yo'q davrlar nol deb olindi: {count} ta",
        "сроки без записей посчитаны как ноль: {count}",
    ),
    "w_edge_periods_may_be_partial": (
        "the first and the last one may not be complete",
        "birinchi va oxirgisi to'liq bo'lmasligi mumkin",
        "первый и последний сроки могут быть неполными",
    ),
    "w_precision_limited": (
        "very large numbers lose some of their last digits",
        "juda katta sonlarning oxirgi xonalari aniq emas",
        "у очень больших чисел последние цифры неточны",
    ),
    "w_division_by_zero": (
        "dividing by zero gave no value",
        "nolga bo'lish qiymat bermadi",
        "деление на ноль не дало значения",
    ),
    "w_similar_categories": (
        "some names differ only in capital letters or spaces",
        "ba'zi nomlar faqat bosh harf yoki bo'shliq bilan farq qiladi",
        "некоторые названия отличаются только большими буквами или пробелами",
    ),
    "w_correlation_not_causation": (
        "a relation does not show a cause",
        "bog'liqlik sababni ko'rsatmaydi",
        "связь не означает причину",
    ),
    "w_small_sample": ("there are few values", "qiymatlar kam", "значений мало"),
    # --- the Excel file ------------------------------------------------------------------------
    "x_summary": ("In short", "Qisqasi", "Коротко"),
    "x_methods": ("How calculated", "Qanday hisoblandi", "Как посчитано"),
    "x_status_col": ("Check", "Tekshiruv", "Проверка"),
}

# What is counted: one, a few (Russian: 2 to 4), many.
NOUNS: dict[str, tuple[tuple[str, ...], tuple[str, ...], tuple[str, ...]]] = {
    "day": (("day", "days"), ("kun",), ("день", "дня", "дней")),
    "week": (("week", "weeks"), ("hafta",), ("неделя", "недели", "недель")),
    "month": (("month", "months"), ("oy",), ("месяц", "месяца", "месяцев")),
    "quarter": (("quarter", "quarters"), ("chorak",), ("квартал", "квартала", "кварталов")),
    "year": (("year", "years"), ("yil",), ("год", "года", "лет")),
    "row": (("row", "rows"), ("ta qator",), ("строка", "строки", "строк")),
}

# Why the sales changed (reports/why.py).
TEXTS |= {
    "why_fell": (
        "Why did sales fall?",
        "Savdo nega kamaydi?",
        "Почему продажи упали?",
    ),
    "why_rose": (
        "Why did sales grow?",
        "Savdo nega ko'paydi?",
        "Почему продажи выросли?",
    ),
    "why_changed": (
        "What changed?",
        "Nima o'zgardi?",
        "Что изменилось?",
    ),
    "why_fell_month": (
        "Why did sales fall in the last full month?",
        "Oxirgi to'liq oyda savdo nega kamaydi?",
        "Почему продажи упали за последний полный месяц?",
    ),
    "why_rose_month": (
        "Why did sales grow in the last full month?",
        "Oxirgi to'liq oyda savdo nega ko'paydi?",
        "Почему продажи выросли за последний полный месяц?",
    ),
    "why_changed_month": (
        "What changed in the last full month?",
        "Oxirgi to'liq oyda nima o'zgardi?",
        "Что изменилось за последний полный месяц?",
    ),
    "why_fell_lately": (
        "Why did sales fall lately?",
        "Oxirgi kunlarda savdo nega kamaydi?",
        "Почему продажи упали в последнее время?",
    ),
    "why_rose_lately": (
        "Why did sales grow lately?",
        "Oxirgi kunlarda savdo nega ko'paydi?",
        "Почему продажи выросли в последнее время?",
    ),
    "why_changed_lately": (
        "What changed lately?",
        "Oxirgi kunlarda nima o'zgardi?",
        "Что изменилось в последнее время?",
    ),
    "why_top_receipts_down": (
        "Mostly because there were fewer receipts",
        "Asosan cheklar soni kamaygani uchun",
        "В основном потому, что чеков стало меньше",
    ),
    "why_top_receipts_up": (
        "Mostly because there were more receipts",
        "Asosan cheklar soni ko'paygani uchun",
        "В основном потому, что чеков стало больше",
    ),
    "why_top_rows_down": (
        "Mostly because there were fewer sales",
        "Asosan savdolar soni kamaygani uchun",
        "В основном потому, что продаж стало меньше",
    ),
    "why_top_rows_up": (
        "Mostly because there were more sales",
        "Asosan savdolar soni ko'paygani uchun",
        "В основном потому, что продаж стало больше",
    ),
    "why_top_average_down": (
        "Mostly because purchases became smaller",
        "Asosan bitta xarid kichraygani uchun",
        "В основном потому, что покупки стали мельче",
    ),
    "why_top_average_up": (
        "Mostly because purchases became bigger",
        "Asosan bitta xarid kattalashgani uchun",
        "В основном потому, что покупки стали крупнее",
    ),
    "why_top_both": (
        "Both the number of purchases and their size played a part",
        "Xaridlar soni ham, bitta xaridning kattaligi ham ta'sir qildi",
        "Повлияли и число покупок, и их размер",
    ),
    "why_top_good": (
        "Of the goods, the most came from {name} ({effect}).",
        "Tovarlardan eng katta ta'sir: {name} ({effect}).",
        "Из товаров сильнее всего повлиял {name} ({effect}).",
    ),
    "why_sheet": (
        "Why it changed",
        "Nega o'zgardi",
        "Почему изменилось",
    ),
    "why_times": (
        "{late}, compared with {early}",
        "{late}. Solishtirildi: {early}",
        "{late}. Сравнение: {early}",
    ),
    "why_was": (
        "Was {before}, now {now}",
        "{before} edi, {now} bo'ldi",
        "Было {before}, стало {now}",
    ),
    "why_effect": (
        "Effect",
        "Ta'siri",
        "Влияние",
    ),
    "why_parts": (
        "Fewer purchases, or smaller ones?",
        "Xaridlar kamaydimi yoki kichraydimi?",
        "Покупок стало меньше или они стали мельче?",
    ),
    "why_kinds": (
        "Prices, quantities or goods?",
        "Narxmi, miqdormi yoki tovarmi?",
        "Цены, количество или товары?",
    ),
    "why_goods": (
        "Which goods made the difference?",
        "Qaysi tovarlar ta'sir qildi?",
        "Какие товары повлияли?",
    ),
    "why_by_category": (
        "Kinds",
        "Toifalar",
        "Категории",
    ),
    "why_by_location": (
        "Branches",
        "Filiallar",
        "Филиалы",
    ),
    "why_receipts": (
        "Number of receipts",
        "Cheklar soni",
        "Количество чеков",
    ),
    "why_rows": (
        "Number of sales",
        "Savdolar soni",
        "Количество продаж",
    ),
    "why_average": (
        "Average purchase",
        "Bitta xaridning o'rtachasi",
        "Средняя покупка",
    ),
    "why_price": (
        "Prices changed",
        "Narxlar o'zgargani",
        "Изменились цены",
    ),
    "why_pieces": (
        "Quantities sold changed",
        "Sotilgan dona o'zgargani",
        "Изменилось проданное количество",
    ),
    "why_new": (
        "New goods",
        "Yangi tovarlar",
        "Новые товары",
    ),
    "why_gone": (
        "Goods no longer sold",
        "Sotilmay qolgan tovarlar",
        "Товары, которые перестали продаваться",
    ),
    "why_other": (
        "Goods without a quantity",
        "Soni yozilmagan tovarlar",
        "Товары без количества",
    ),
    "why_is_new": (
        "not sold before",
        "oldin sotilmagan",
        "раньше не продавался",
    ),
    "why_is_gone": (
        "not sold in this period",
        "bu davrda sotilmagan",
        "в этот период не продавался",
    ),
    "why_empty": (
        "(empty)",
        "(bo'sh)",
        "(пусто)",
    ),
    "why_beside": (
        "What the file does not say",
        "Fayl bilmaydigan narsalar",
        "Чего нет в файле",
    ),
    "why_closed": (
        "Days without a sale: {now}, and {before} in the period before",
        "Savdosiz kunlar: {now} ta, oldingi davrda {before} ta",
        "Дней без продаж: {now}, в прошлом периоде {before}",
    ),
    "why_about": (
        "(approximate date)",
        "(taxminiy sana)",
        "(дата приблизительная)",
    ),
    "why_day_then": (
        "On those days {inside} a day on average, on the others {outside}.",
        "Shu kunlari kuniga o'rtacha {inside}, boshqa kunlari {outside}.",
        "В эти дни в среднем {inside} в день, в остальные {outside}.",
    ),
    "why_honest": (
        (
            "The numbers are worked out from the file. That a holiday or an event fell on "
            "these days does not prove it was the cause."
        ),
        (
            "Raqamlar fayldan hisoblangan. Bayram yoki voqea shu kunlarga to'g'ri kelgani "
            "uning sabab ekanini isbotlamaydi."
        ),
        (
            "Числа посчитаны по файлу. То, что праздник или событие пришлись на эти дни, не "
            "доказывает, что причина в них."
        ),
    ),
    "l_why_left_out": (
        (
            "Why the sales changed is not told: the calculations behind it could not all be "
            "made and checked."
        ),
        "Savdo nega o'zgargani aytilmadi: buning hisoblari to'liq bajarilib, tekshirib bo'lmadi.",
        "Почему изменились продажи, не сказано: не все расчёты удалось выполнить и проверить.",
    ),
    "why_event_new_year": (
        "New Year and the days before it",
        "Yangi yil va undan oldingi kunlar",
        "Новый год и дни перед ним",
    ),
    "why_event_women": (
        "Run-up to 8 March",
        "8-mart arafasi",
        "Канун 8 Марта",
    ),
    "why_event_navruz": (
        "Run-up to Navruz",
        "Navro'z arafasi",
        "Канун Навруза",
    ),
    "why_event_memory": (
        "9 May",
        "9-may",
        "9 Мая",
    ),
    "why_event_independence": (
        "Independence Day",
        "Mustaqillik kuni",
        "День независимости",
    ),
    "why_event_teachers": (
        "Teachers' Day",
        "Ustozlar kuni",
        "День учителя",
    ),
    "why_event_constitution": (
        "Constitution Day",
        "Konstitutsiya kuni",
        "День Конституции",
    ),
    "why_event_ramadan": (
        "Ramadan",
        "Ramazon oyi",
        "Рамазан",
    ),
    "why_event_eid": (
        "Eid al-Fitr",
        "Ramazon hayiti",
        "Рамазан хайит",
    ),
    "why_event_sacrifice": (
        "Eid al-Adha",
        "Qurbon hayiti",
        "Курбан хайит",
    ),
}

STRINGS = {
    language: {key: texts[at] for key, texts in TEXTS.items()}
    for at, language in enumerate(LANGUAGES)
}


def _form(count: float, forms: tuple[str, ...]) -> str:
    """The form of a noun that goes with a number. Uzbek has one, English two, Russian three."""
    if len(forms) == 3:
        last, teens = int(count) % 10, 11 <= int(count) % 100 <= 14
        if last == 1 and not teens:
            return forms[0]
        return forms[1] if 2 <= last <= 4 and not teens else forms[2]
    return forms[0] if count == 1 else forms[-1]


class Words:
    """The wording of one language; an unknown key is a bug, not a blank."""

    def __init__(self, language: str):
        self.language = language if language in STRINGS else "en"
        self._strings = STRINGS[self.language]

    def __call__(self, key: str, **values) -> str:
        text = self._strings[key]
        return text.format(**values) if values else text

    def maybe(self, key: str, fallback: str | None = None) -> str | None:
        return self._strings.get(key, fallback)

    def many(self, count: int, noun: str, written: str | None = None) -> str:
        """What is counted, with its number: "5 weeks". `written`: the number as `fmt` has it."""
        forms = NOUNS[noun][LANGUAGES.index(self.language)]
        return f"{count if written is None else written} {_form(count, forms)}"

    def status(self, status: str) -> str:
        return self(f"status_{status}")

    def reason(self, code: str | None) -> str:
        if not code:
            return self("r_other")
        return self.maybe(f"r_{code}") or self("r_other")

    def trust(self, verification: dict) -> str:
        """What the status of a whole report means."""
        overall = verification["overall"] or "unverified"
        return self("trust_reading" if verification.get("reading") else f"trust_{overall}")

    def doubt(self, check: dict) -> str | None:
        """What to say above the numbers of a section that is not fully verified."""
        if check["status"] == "partially_verified" and check.get("reason") == "reading":
            return self("guessed_note")
        key = {"unverified": "unverified_note", "partially_verified": "partial_note"}
        if check["status"] not in key:
            return None
        return self(key[check["status"]], reason=self.reason(check.get("reason")))

    def how_read(self, content: dict) -> list[tuple[str, bool]]:
        """Lines on how a report's file was read, each with whether the user should check it."""
        notes, confirmed = content.get("reading") or [], content.get("reading_confirmed")
        lines = [(self._note(note), not note["sure"] and not confirmed) for note in notes]
        if confirmed and any(not note["sure"] for note in notes):
            lines.append((self("reading_confirmed"), False))
        return lines

    def _note(self, note: dict) -> str:
        key = f"n_{note['code']}"
        if note.get("count") and self.maybe(f"{key}_many"):
            key += "_many"
        if not note["sure"] and self.maybe(f"{key}_unsure"):
            key += "_unsure"
        between = " × " if note["code"] == "multiplied" else ", "
        names = between.join(str(name) for name in note.get("names", ()))
        more = note.get("count", 0) - len(note.get("names", ()))
        facts = {k: note.get(k) for k in ("written", "read", "row", "count")}
        facts["role"] = self(f"role_{note['role']}") if "role" in note else ""
        facts["name"] = note.get("name") or "?"
        return self(key, **facts, names=f"{names}, +{more}" if names and more > 0 else names)

    def warning(self, code: str, count: int | None) -> str | None:
        text = self.maybe(f"w_{code}")
        if text is None:
            return None
        return text.format(count=count if count is not None else "")

    def function(self, fn: str) -> str:
        return self.maybe(f"fn_{fn}") or fn

    def operation(self, operation: str) -> str:
        return self.maybe(f"op_{operation}") or operation

    def title(self, section: dict) -> str:
        """The heading of a section. A calculation the user picked is named by what it does."""
        if section["title"] != "s_run":
            return self(section["title"])
        columns = ", ".join(section.get("columns", []))
        return self.operation(section["operation"]) + (f": {columns}" if columns else "")

    def measure(self, measure: dict) -> str:
        if measure["column"] is None:
            return self("records")
        return self("of_column", fn=self.function(measure["fn"]), column=measure["column"])
