"""Every word a report says, in English and Uzbek (Latin script).

Reports keep codes and numbers in their stored content and are worded only when a file is made,
so the wording lives in one place and a missing translation is caught by a test. Uzbek uses the
plain apostrophe, as the web app does.
"""

LANGUAGES = ("en", "uz")

STRINGS: dict[str, dict[str, str]] = {
    "en": {
        "app": "DATAANALIX",
        "report": "Report",
        "kind_sales": "Sales report",
        "kind_runs": "Analysis report",
        "generated": "Generated",
        "dataset": "Dataset",
        "file": "File",
        "version_original": "Original file",
        "version_cleaned": "Cleaned version",
        "sheet": "Sheet",
        "rows": "Rows",
        "columns": "Columns",
        "fingerprint": "File fingerprint (SHA-256, first 12)",
        "report_id": "Report ID",
        "columns_used": "Columns used",
        "role_date": "Date",
        "role_amount": "Sales amount",
        "role_product": "Product",
        "role_category": "Category",
        "role_location": "Store or city",
        "role_quantity": "Quantity",
        "status_verified": "Verified",
        "status_partially_verified": "Partly verified",
        "status_unverified": "Not independently verified",
        "status_failed": "Verification failed",
        "status_error": "Not calculated",
        "status_skipped": "Skipped",
        "trust_title": "How far to trust these numbers",
        "trust_verified": "Every number in this report was calculated a second time by a separate "
        "checker that uses no AI, and matched. That confirms the arithmetic. Whether the file "
        "itself is complete and right, only you can know.",
        "trust_reading": "Every number was calculated a second time and matched, but a part of the "
        "file could be read in more than one way, and the likeliest one was taken. Please look at "
        '"How the file was read" below.',
        "trust_partially_verified": "Nothing disagreed, but some numbers could not be calculated a "
        "second time. Sections marked below are not confirmed.",
        "trust_unverified": "These numbers come from the analytics engine but were not checked a "
        "second time. Do not treat them as confirmed.",
        "trust_failed": "At least one section failed verification. Its numbers are not shown. "
        "The other sections are labelled with their own status.",
        "trust_counts": "Sections: {verified} verified, {partially_verified} partly verified, "
        "{unverified} not independently verified, {failed} failed, {errors} not calculated.",
        "withheld": "The numbers of this section are not shown because verification failed.",
        "not_calculated": "This section could not be calculated: {reason}.",
        "skipped": "This section was skipped: {reason}.",
        "reused": "Reused an earlier calculation of the same question on the same file.",
        "unverified_note": "These numbers were not checked a second time ({reason}). Treat them "
        "as unconfirmed.",
        "partial_note": "Some numbers could not be calculated a second time ({reason}). Treat "
        "them as not fully confirmed.",
        "guessed_note": "Calculated twice with the same result, but a part of the file was read by "
        'guess. See "How the file was read".',
        "reading_title": "How the file was read",
        "reading_check": "Please check",
        "reading_confirmed": "The person who made this report looked at this and confirmed it.",
        "n_number": 'Numbers in "{name}": {written} was read as {read}.',
        "n_number_unsure": 'Numbers in "{name}": {written} was read as {read}, but it could mean '
        "another number.",
        "n_date": 'Dates in "{name}": {written} was read as {read} (day, month, year).',
        "n_date_unsure": 'Dates in "{name}": {written} was read as {read} (day, month, year). '
        "The month may come first instead.",
        "n_moment": 'Times in "{name}" are told in Tashkent time: {written} was read as {read} '
        "(day, month, year).",
        "n_unclear": '"{name}" was left as text, because {written} can be two different numbers.',
        "n_not_number": '"{name}" has entries that are not numbers, such as {written}.',
        "n_title": "Lines above the table that are not data: {count}.",
        "n_totals": "Total rows and what is written under them, left out of the sums: {count}. The "
        "first one: {written}.",
        "n_totals_unsure": "Total rows left out of the sums: {count}. The first one: {written}. A "
        "total written in the file differs from the sum of its rows.",
        "n_maybe_total": "Rows that look like totals but were counted as sales: {count}. The first "
        "one is row {row} of the table: {written}.",
        "n_joined": "Sheets with the same columns were put together: {names}.",
        "n_multiplied": "The file has no column for the amount of a sale, so it was calculated: "
        "{names}. Discounts are not counted.",
        "n_chosen": '{role}: the column "{name}" was taken, but another one may fit too.',
        "n_sheet": 'Only the sheet "{name}" is in this report. Not included: {names}.',
        "n_sheet_unsure": 'The sheet "{name}" was taken for this report. Not included: {names}.',
        "key_findings": "Key findings",
        "findings_note": "Written by fixed rules from numbers that were verified or partly "
        "verified. Nothing here comes from AI.",
        "no_findings": "No findings could be drawn from verified numbers.",
        "ai_title": "AI-written summary and recommendations",
        "ai_note": "Written by an AI model from the results above. It is interpretation, not a "
        "verified result: every number in it was checked to appear in the results, but the "
        "conclusions were not checked.",
        "ai_summary": "Summary",
        "ai_recommendations": "Recommendations",
        "ai_caveats": "Cautions",
        "ai_off": "No AI summary was requested.",
        "ai_unavailable": "An AI summary was requested but the AI provider was not available.",
        "ai_withheld": "An AI summary was written but withheld: it contained a number that is not "
        "in the results.",
        "ai_disabled": "An AI summary was not written because sending results to the AI provider "
        "is turned off.",
        "methods": "Methods and checks",
        "method_operation": "Calculation",
        "method_columns": "Columns",
        "method_rows": "Rows used",
        "method_status": "Status",
        "method_run": "Run ID",
        "method_text": "Every figure comes from the DATAANALIX analytics engine, calculated from "
        "the uploaded file. A separate checker that uses no AI then reads the file again and "
        "calculates the same numbers with its own code. The status of each section is the "
        "outcome of that check.",
        "limitations": "Limitations",
        "privacy": "This report holds totals and labels only. It does not contain rows of your "
        "file.",
        "page": "Page",
        "of": "of",
        "more_rows": "{count} more rows are in the Excel file.",
        "all_in_excel": "Showing {shown} of {total}. The Excel file holds the full list.",
        "top": "Highest",
        "bottom": "Lowest",
        "share": "Share, %",
        "value": "Value",
        "label": "Label",
        "column": "Column",
        "count": "Count",
        "missing": "Missing",
        "total": "Total",
        "mean": "Average",
        "median": "Median",
        "min": "Smallest",
        "max": "Largest",
        "period": "Period",
        "rows_in_period": "Records",
        "change": "Change",
        "change_percent": "Change, %",
        "first": "First",
        "second": "Second",
        "difference": "Difference",
        "ratio": "Ratio",
        "group": "Group",
        "groups_shown": "Groups: {count}",
        "distinct": "Distinct values",
        "other": "All others",
        "correlation": "Correlation",
        "pairs": "Pairs",
        "pair_rows": "Rows used",
        "std_dev": "Standard deviation",
        "from": "From",
        "to": "To",
        "quantile": "Percentile",
        "histogram": "Histogram",
        # section titles
        "s_overview": "Sales overview",
        "s_quantity": "Quantity sold",
        "s_trend": "Sales over time",
        "s_daily": "An average day",
        "s_products": "Products by sales",
        "s_categories": "Categories by sales",
        "s_locations": "Sales by store or city",
        "s_quality": "Data quality",
        "s_run": "Calculation",
        # operation names
        "op_summary": "Summary of columns",
        "op_frequency": "Frequency of values",
        "op_aggregate": "Totals by group",
        "op_ranking": "Ranking",
        "op_compare": "Comparison",
        "op_trend": "Trend over time",
        "op_correlation": "Correlation",
        "op_distribution": "Distribution",
        "op_ratio": "Ratio",
        "op_crosstab": "Cross-tabulation",
        "op_outliers": "Outliers",
        "op_profile": "Duplicate rows",
        "op_rows": "Rows",
        "of_column": "{fn} of {column}",
        "fn_count": "Count",
        "fn_unique": "Distinct count",
        "fn_sum": "Sum",
        "fn_mean": "Average",
        "fn_median": "Median",
        "fn_min": "Smallest",
        "fn_max": "Largest",
        "fn_variance": "Variance",
        "fn_std_dev": "Standard deviation",
        "records": "Records",
        # an average day
        "average_day": "Sales on an average day",
        "days_with_sales": "Days that have sales",
        # quality
        "q_rows": "Rows in the sheet",
        "q_duplicates": "Duplicate rows",
        "q_duplicates_percent": "Duplicate rows, %",
        # reasons (verification and calculation)
        "r_mismatch": "a recalculated number differs from the stored one",
        "r_too_large": "the table is too large to check again",
        "r_busy": "the checker was busy",
        "r_timeout": "the check ran out of time",
        "r_unsupported_operation": "this kind of result has no second calculation yet",
        "r_run_not_recorded": "the calculation could not be saved to the history",
        "r_file_not_ready": "the file was not ready",
        "r_verification_error": "the checker failed",
        "r_precision_limited": "numbers beyond exact precision",
        "r_dataset_changed": "the file is not the one the result was calculated from",
        "r_reading": "a part of the file was read by guess",
        "r_other": "see the verification record",
        "r_analysis_wrong_type": "a column does not hold the kind of values needed",
        "r_analysis_too_many_groups": "there are too many different values to list",
        "r_analysis_too_large": "the file is too large for this calculation",
        "r_analysis_timeout": "the calculation ran out of time",
        "r_analysis_busy": "the server was busy",
        "r_analysis_bad_column": "a column was not found",
        "r_analysis_failed": "the calculation failed",
        "r_report_time_limit": "the report ran out of time",
        "r_profile_missing": "the dataset has no stored data profile",
        "r_no_rows": "no rows matched",
        "r_not_found": "the calculation is no longer in the history",
        # findings
        "f_total": "Total sales are {total} over {rows} records, an average of {mean} per record.",
        "f_total_range": "Sales cover {first} to {last}.",
        "f_average_day": "An average day brings {value}, over the {count} days that have sales.",
        "f_best_period": "The best {period} was {label} with {value}.",
        "f_worst_period": "The weakest {period} was {label} with {value}.",
        "f_trend_up": "In the last {count} {periods} sales were {percent}% higher than in the "
        "{count} before.",
        "f_trend_down": "In the last {count} {periods} sales were {percent}% lower than in the "
        "{count} before.",
        "f_trend_same": "Sales show no clear change: the last {count} {periods} and the {count} "
        "before differ by {percent}%, which is usual for this file.",
        "f_top_item": "{label} is first by sales with {value}, {share}% of the total.",
        "f_top3": "The three highest account for {share}% of the total.",
        "f_bottom_item": "{label} is last of the ranked values with {value}.",
        "f_duplicates": "{count} duplicate rows ({percent}% of rows) were found. Check that "
        "sales are not counted twice.",
        "f_same_rows": "{count} rows ({percent}%) are the same as another row. That is normal when "
        "the same goods are sold several times a day.",
        "f_missing": "{count} values of the sales amount are missing and were left out.",
        "p_day": "day",
        "p_week": "week",
        "p_month": "month",
        "p_quarter": "quarter",
        "p_year": "year",
        "pp_day": "days",
        "pp_week": "weeks",
        "pp_month": "months",
        "pp_quarter": "quarters",
        "pp_year": "years",
        # limitations
        "l_columns_guessed": "Columns were chosen from their names and numbers. Check the list of "
        "columns used and generate the report again with other columns if one is wrong.",
        "l_no_amount": "No numeric sales column was found, so no sales report can be made.",
        "l_no_date": "No date column was found, so there is no trend over time.",
        "l_amount_is_price": "The sales amount column is a price. Totals are sums of the price "
        "column, not price times quantity.",
        "l_section_cap": "Tables show up to {rows} rows and charts up to {points} points. Excel "
        "holds more.",
        "l_partial_edge": "A first or last period that the file covers only in part is on the "
        "chart, but was not used to find the weakest period or a change.",
        "l_ai_numbers": "Numbers in the AI text are checked to appear in the results; the "
        "conclusions are not verified.",
        "l_currency": "Amounts are shown as they are in the file, without a currency.",
        "l_no_profile": "Duplicate rows are not reported because the dataset has no stored data "
        "profile.",
        # warnings from the engine
        "w_missing_excluded": "{count} missing values were left out",
        "w_invalid_excluded": "{count} unreadable values were left out",
        "w_periods_without_rows": "{count} periods have no records and count as zero",
        "w_edge_periods_may_be_partial": "the first and last periods may be partial",
        "w_top_bottom_overlap": "few categories: the highest and lowest lists overlap",
        "w_precision_limited": "very large numbers lose exactness",
        "w_division_by_zero": "a division by zero gave no value",
        "w_similar_categories": "some labels differ only in capitals or spaces",
        "w_correlation_not_causation": "correlation does not show cause",
        "w_small_sample": "the sample is small",
        # excel
        "x_summary": "Summary",
        "x_methods": "Methods",
        "x_chart": "Chart",
        "x_status_col": "Status",
    },
    "uz": {
        "app": "DATAANALIX",
        "report": "Hisobot",
        "kind_sales": "Savdo hisoboti",
        "kind_runs": "Tahlil hisoboti",
        "generated": "Tayyorlangan",
        "dataset": "Dataset",
        "file": "Fayl",
        "version_original": "Asl fayl",
        "version_cleaned": "Tozalangan versiya",
        "sheet": "Varaq",
        "rows": "Qatorlar",
        "columns": "Ustunlar",
        "fingerprint": "Fayl izi (SHA-256, dastlabki 12)",
        "report_id": "Hisobot ID",
        "columns_used": "Ishlatilgan ustunlar",
        "role_date": "Sana",
        "role_amount": "Savdo summasi",
        "role_product": "Mahsulot",
        "role_category": "Kategoriya",
        "role_location": "Do'kon yoki shahar",
        "role_quantity": "Miqdor",
        "status_verified": "Tasdiqlangan",
        "status_partially_verified": "Qisman tasdiqlangan",
        "status_unverified": "Mustaqil tekshirilmagan",
        "status_failed": "Tekshiruvdan o'tmadi",
        "status_error": "Hisoblanmadi",
        "status_skipped": "O'tkazib yuborildi",
        "trust_title": "Bu sonlarga qanchalik ishonish mumkin",
        "trust_verified": "Hisobotdagi har bir son AI ishlatmaydigan alohida tekshiruvchi "
        "tomonidan ikkinchi marta hisoblandi va mos keldi. Bu hisob-kitob to'g'riligini "
        "bildiradi. Fayldagi ma'lumotning o'zi to'liq va to'g'riligini esa faqat siz bilasiz.",
        "trust_reading": "Har bir son ikki marta hisoblandi va mos keldi, lekin faylning bir "
        "qismini turlicha o'qish mumkin edi va eng ehtimollisi olindi. Quyidagi \"Fayl qanday "
        "o'qildi\" qismini ko'rib chiqing.",
        "trust_partially_verified": "Hech narsa farq qilmadi, lekin ba'zi sonlarni ikkinchi marta "
        "hisoblab bo'lmadi. Quyida belgilangan bo'limlar to'liq tasdiqlanmagan.",
        "trust_unverified": "Bu sonlar tahlil dvigatelidan olingan, lekin ikkinchi marta "
        "tekshirilmagan. Ularni tasdiqlangan deb hisoblamang.",
        "trust_failed": "Kamida bitta bo'lim tekshiruvdan o'tmadi. Uning sonlari ko'rsatilmaydi. "
        "Boshqa bo'limlar o'z holati bilan belgilangan.",
        "trust_counts": "Bo'limlar: {verified} tasdiqlangan, {partially_verified} qisman "
        "tasdiqlangan, {unverified} mustaqil tekshirilmagan, {failed} tekshiruvdan o'tmagan, "
        "{errors} hisoblanmagan.",
        "withheld": "Tekshiruvdan o'tmagani uchun bu bo'limning sonlari ko'rsatilmaydi.",
        "not_calculated": "Bu bo'limni hisoblab bo'lmadi: {reason}.",
        "skipped": "Bu bo'lim o'tkazib yuborildi: {reason}.",
        "reused": "Shu fayldagi xuddi shu savolning avvalgi hisobi qayta ishlatildi.",
        "unverified_note": "Bu sonlar ikkinchi marta tekshirilmagan ({reason}). Ularni "
        "tasdiqlanmagan deb hisoblang.",
        "partial_note": "Ba'zi sonlarni ikkinchi marta hisoblab bo'lmadi ({reason}). Ularni "
        "to'liq tasdiqlanmagan deb hisoblang.",
        "guessed_note": "Ikki marta hisoblandi va mos keldi, lekin faylning bir qismi taxmin bilan "
        "o'qilgan. \"Fayl qanday o'qildi\" qismiga qarang.",
        "reading_title": "Fayl qanday o'qildi",
        "reading_check": "Tekshiring",
        "reading_confirmed": "Hisobotni yaratgan odam buni ko'rib chiqdi va tasdiqladi.",
        "n_number": '"{name}" ustunidagi sonlar: {written} yozuvi {read} deb o\'qildi.',
        "n_number_unsure": '"{name}" ustunidagi sonlar: {written} yozuvi {read} deb o\'qildi, '
        "lekin u boshqa sonni bildirishi ham mumkin.",
        "n_date": '"{name}" ustunidagi sanalar: {written} yozuvi {read} deb o\'qildi (kun, oy, '
        "yil).",
        "n_date_unsure": '"{name}" ustunidagi sanalar: {written} yozuvi {read} deb o\'qildi (kun, '
        "oy, yil). Balki oy oldin yozilgandir.",
        "n_moment": '"{name}" ustunidagi vaqtlar Toshkent vaqti bilan olindi: {written} yozuvi '
        "{read} deb o'qildi (kun, oy, yil).",
        "n_unclear": '"{name}" ustuni matn deb qoldirildi: {written} yozuvi ikki xil sonni '
        "bildirishi mumkin.",
        "n_not_number": '"{name}" ustunida son bo\'lmagan yozuvlar bor, masalan: {written}.',
        "n_title": "Jadval ustidagi ma'lumot bo'lmagan qatorlar: {count} ta.",
        "n_totals": "Jami qatorlari va ularning ostidagi yozuvlar savdoga qo'shilmadi: {count} ta. "
        "Birinchisi: {written}.",
        "n_totals_unsure": "Jami qatorlari savdoga qo'shilmadi: {count} ta. Birinchisi: {written}. "
        "Faylda yozilgan jami o'z qatorlarining yig'indisiga teng emas.",
        "n_maybe_total": "Jami qatoriga o'xshagan, lekin savdo deb hisoblangan qatorlar: {count} "
        "ta. Birinchisi jadvalning {row}-qatori: {written}.",
        "n_joined": "Ustunlari bir xil varaqlar birlashtirildi: {names}.",
        "n_multiplied": "Faylda savdo summasi ustuni yo'q, shuning uchun u hisoblab chiqildi: "
        "{names}. Chegirmalar hisobga olinmagan.",
        "n_chosen": "{role}: \"{name}\" ustuni olindi, lekin boshqasi ham to'g'ri kelishi mumkin.",
        "n_sheet": 'Bu hisobotda faqat "{name}" varag\'i bor. Kirmagan varaqlar: {names}.',
        "n_sheet_unsure": 'Hisobot uchun "{name}" varag\'i olindi. Kirmagan varaqlar: {names}.',
        "key_findings": "Asosiy xulosalar",
        "findings_note": "Tasdiqlangan yoki qisman tasdiqlangan sonlardan qat'iy qoidalar bilan "
        "yozilgan. Bu yerda AI ishtirok etmagan.",
        "no_findings": "Tasdiqlangan sonlardan xulosa chiqarib bo'lmadi.",
        "ai_title": "AI yozgan xulosa va tavsiyalar",
        "ai_note": "AI model yuqoridagi natijalardan yozgan. Bu talqin, tasdiqlangan natija "
        "emas: undagi har bir son natijalarda borligi tekshirilgan, lekin xulosalar "
        "tekshirilmagan.",
        "ai_summary": "Xulosa",
        "ai_recommendations": "Tavsiyalar",
        "ai_caveats": "Ehtiyot choralari",
        "ai_off": "AI xulosasi so'ralmagan.",
        "ai_unavailable": "AI xulosasi so'ralgan, lekin AI provayder mavjud emas edi.",
        "ai_withheld": "AI xulosasi yozilgan, lekin natijalarda yo'q son borligi uchun "
        "ko'rsatilmadi.",
        "ai_disabled": "Natijalarni AI provayderga yuborish o'chirilgani uchun AI xulosasi "
        "yozilmadi.",
        "methods": "Usullar va tekshiruvlar",
        "method_operation": "Hisob",
        "method_columns": "Ustunlar",
        "method_rows": "Ishlatilgan qatorlar",
        "method_status": "Holat",
        "method_run": "Hisob ID",
        "method_text": "Har bir son yuklangan fayldan DATAANALIX tahlil dvigateli bilan "
        "hisoblangan. Keyin AI ishlatmaydigan alohida tekshiruvchi faylni qayta o'qib, "
        "o'z kodi bilan xuddi shu sonlarni hisoblaydi. Har bir bo'limning holati shu "
        "tekshiruv natijasidir.",
        "limitations": "Cheklovlar",
        "privacy": "Hisobotda faqat jami sonlar va yorliqlar bor. Faylingizdagi qatorlar yo'q.",
        "page": "Sahifa",
        "of": "/",
        "more_rows": "Yana {count} ta qator Excel faylida.",
        "all_in_excel": "{total} tadan {shown} tasi ko'rsatilgan. To'liq ro'yxat Excel faylida.",
        "top": "Eng yuqori",
        "bottom": "Eng past",
        "share": "Ulush, %",
        "value": "Qiymat",
        "label": "Yorliq",
        "column": "Ustun",
        "count": "Soni",
        "missing": "Yo'q qiymat",
        "total": "Jami",
        "mean": "O'rtacha",
        "median": "Median",
        "min": "Eng kichik",
        "max": "Eng katta",
        "period": "Davr",
        "rows_in_period": "Yozuvlar",
        "change": "O'zgarish",
        "change_percent": "O'zgarish, %",
        "first": "Birinchi",
        "second": "Ikkinchi",
        "difference": "Farq",
        "ratio": "Nisbat",
        "group": "Guruh",
        "groups_shown": "Guruhlar: {count}",
        "distinct": "Noyob qiymatlar",
        "other": "Qolganlari",
        "correlation": "Korrelyatsiya",
        "pairs": "Juftliklar",
        "pair_rows": "Ishlatilgan qatorlar",
        "std_dev": "Standart og'ish",
        "from": "Dan",
        "to": "Gacha",
        "quantile": "Persentil",
        "histogram": "Gistogramma",
        "s_overview": "Savdo ko'rsatkichlari",
        "s_quantity": "Sotilgan miqdor",
        "s_trend": "Vaqt bo'yicha savdo",
        "s_daily": "Kunlik o'rtacha",
        "s_products": "Mahsulotlar bo'yicha savdo",
        "s_categories": "Kategoriyalar bo'yicha savdo",
        "s_locations": "Do'kon yoki shahar bo'yicha savdo",
        "s_quality": "Ma'lumot sifati",
        "s_run": "Hisob",
        "op_summary": "Ustunlar xulosasi",
        "op_frequency": "Qiymatlar chastotasi",
        "op_aggregate": "Guruhlar bo'yicha jami",
        "op_ranking": "Reyting",
        "op_compare": "Taqqoslash",
        "op_trend": "Vaqt bo'yicha trend",
        "op_correlation": "Korrelyatsiya",
        "op_distribution": "Taqsimot",
        "op_ratio": "Nisbat",
        "op_crosstab": "Kesishma jadvali",
        "op_outliers": "Chetki qiymatlar",
        "op_profile": "Takroriy qatorlar",
        "op_rows": "Qatorlar",
        "of_column": "{column}: {fn}",
        "fn_count": "Soni",
        "fn_unique": "Noyob soni",
        "fn_sum": "Jami",
        "fn_mean": "O'rtacha",
        "fn_median": "Median",
        "fn_min": "Eng kichik",
        "fn_max": "Eng katta",
        "fn_variance": "Dispersiya",
        "fn_std_dev": "Standart og'ish",
        "records": "Yozuvlar",
        "average_day": "Kuniga o'rtacha savdo",
        "days_with_sales": "Savdo yozilgan kunlar",
        "q_rows": "Varaqdagi qatorlar",
        "q_duplicates": "Takroriy qatorlar",
        "q_duplicates_percent": "Takroriy qatorlar, %",
        "r_mismatch": "qayta hisoblangan son saqlangan sondan farq qiladi",
        "r_too_large": "jadval qayta tekshirish uchun juda katta",
        "r_busy": "tekshiruvchi band edi",
        "r_timeout": "tekshiruv vaqti tugadi",
        "r_unsupported_operation": "bu turdagi natija uchun ikkinchi hisob hali yo'q",
        "r_run_not_recorded": "hisobni tarixga saqlab bo'lmadi",
        "r_file_not_ready": "fayl tayyor emas edi",
        "r_verification_error": "tekshiruvchi xatoga uchradi",
        "r_precision_limited": "aniq hisoblash chegarasidan katta sonlar",
        "r_dataset_changed": "fayl natija hisoblangan fayl emas",
        "r_reading": "faylning bir qismi taxmin bilan o'qilgan",
        "r_other": "tekshiruv yozuviga qarang",
        "r_analysis_wrong_type": "ustunda kerakli turdagi qiymatlar yo'q",
        "r_analysis_too_many_groups": "turli qiymatlar ro'yxatga sig'maydigan darajada ko'p",
        "r_analysis_too_large": "fayl bu hisob uchun juda katta",
        "r_analysis_timeout": "hisob vaqti tugadi",
        "r_analysis_busy": "server band edi",
        "r_analysis_bad_column": "ustun topilmadi",
        "r_analysis_failed": "hisob bajarilmadi",
        "r_report_time_limit": "hisobot vaqti tugadi",
        "r_profile_missing": "datasetning saqlangan ma'lumot profili yo'q",
        "r_no_rows": "hech bir qator mos kelmadi",
        "r_not_found": "hisob endi tarixda yo'q",
        "f_total": "Jami savdo {total}: {rows} ta yozuv bo'yicha, har bir yozuvga o'rtacha {mean}.",
        "f_total_range": "Savdo {first} dan {last} gacha bo'lgan davrni qamrab oladi.",
        "f_average_day": "Kuniga o'rtacha savdo {value}: savdo yozilgan {count} kun bo'yicha.",
        "f_best_period": "Eng yaxshi {period} {label} bo'ldi: {value}.",
        "f_worst_period": "Eng zaif {period} {label} bo'ldi: {value}.",
        "f_trend_up": "Oxirgi {count} {period}da savdo undan oldingi {count} {period}dagidan "
        "{percent}% ko'p bo'ldi.",
        "f_trend_down": "Oxirgi {count} {period}da savdo undan oldingi {count} {period}dagidan "
        "{percent}% kam bo'ldi.",
        "f_trend_same": "Savdoda aniq o'zgarish yo'q: oxirgi {count} {period} undan oldingi "
        "{count} {period}dan {percent}% farq qiladi, bu shu fayl uchun odatdagi tebranish.",
        "f_top_item": "Savdo bo'yicha {label} birinchi: {value}, jamining {share}% i.",
        "f_top3": "Eng yuqori uchtasi jamining {share}% ini tashkil qiladi.",
        "f_bottom_item": "Reytingdagi qiymatlar ichida {label} oxirgi: {value}.",
        "f_duplicates": "{count} ta takroriy qator topildi (qatorlarning {percent}% i). Savdo ikki "
        "marta sanalmaganini tekshiring.",
        "f_same_rows": "{count} ta qator ({percent}%) boshqa bir qator bilan aynan bir xil. Bir "
        "xil mahsulot bir kunda bir necha marta sotilsa, bu tabiiy.",
        "f_missing": "Savdo summasining {count} ta qiymati yo'q va hisobga olinmadi.",
        "p_day": "kun",
        "p_week": "hafta",
        "p_month": "oy",
        "p_quarter": "chorak",
        "p_year": "yil",
        "pp_day": "kun",
        "pp_week": "hafta",
        "pp_month": "oy",
        "pp_quarter": "chorak",
        "pp_year": "yil",
        "l_columns_guessed": "Ustunlar nomi va ichidagi sonlarga qarab tanlandi. Ishlatilgan "
        "ustunlar ro'yxatini tekshiring; biri noto'g'ri bo'lsa, boshqa ustunlar bilan hisobotni "
        "qayta tuzing.",
        "l_no_amount": "Savdo summasi uchun sonli ustun topilmadi, shuning uchun savdo hisobotini "
        "tuzib bo'lmaydi.",
        "l_no_date": "Sana ustuni topilmadi, shuning uchun vaqt bo'yicha trend yo'q.",
        "l_amount_is_price": "Savdo summasi ustuni narx ekan. Jami sonlar narx ustunining "
        "yig'indisi, narx va miqdor ko'paytmasi emas.",
        "l_section_cap": "Jadvallarda {rows} tagacha qator, grafiklarda {points} tagacha nuqta "
        "ko'rsatiladi. Excelda ko'proq bor.",
        "l_partial_edge": "Fayl faqat bir qismini qamragan birinchi yoki oxirgi davr grafikda bor, "
        "lekin eng zaif davrni va o'zgarishni topishda ishlatilmadi.",
        "l_ai_numbers": "AI matnidagi sonlar natijalarda borligi tekshirilgan; xulosalar "
        "tasdiqlanmagan.",
        "l_currency": "Summalar fayldagidek, valyutasiz ko'rsatilgan.",
        "l_no_profile": "Datasetning saqlangan ma'lumot profili yo'qligi uchun takroriy "
        "qatorlar haqida xabar berilmaydi.",
        "w_missing_excluded": "{count} ta yo'q qiymat hisobga olinmadi",
        "w_invalid_excluded": "{count} ta o'qib bo'lmaydigan qiymat hisobga olinmadi",
        "w_periods_without_rows": "{count} ta davrda yozuv yo'q va nol deb hisoblandi",
        "w_edge_periods_may_be_partial": "birinchi va oxirgi davr to'liq bo'lmasligi mumkin",
        "w_top_bottom_overlap": "kategoriyalar kam: eng yuqori va eng past ro'yxatlar mos tushadi",
        "w_precision_limited": "juda katta sonlarning aniqligi pasayadi",
        "w_division_by_zero": "nolga bo'lish qiymat bermadi",
        "w_similar_categories": "ba'zi yorliqlar faqat bosh harf yoki bo'shliq bilan farq qiladi",
        "w_correlation_not_causation": "korrelyatsiya sababni ko'rsatmaydi",
        "w_small_sample": "tanlama kichik",
        "x_summary": "Xulosa",
        "x_methods": "Usullar",
        "x_chart": "Grafik",
        "x_status_col": "Holat",
    },
}


def missing_keys() -> list[str]:
    """Keys one language has and the other lacks. Empty when the translations are complete."""
    en, uz = set(STRINGS["en"]), set(STRINGS["uz"])
    return sorted(en ^ uz)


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

    def status(self, status: str) -> str:
        return self(f"status_{status}")

    def reason(self, code: str | None) -> str:
        if not code:
            return self("r_other")
        return self.maybe(f"r_{code}") or self("r_other")

    def period(self, name: str, many: bool = False) -> str:
        return self.maybe(f"{'pp' if many else 'p'}_{name}") or name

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
