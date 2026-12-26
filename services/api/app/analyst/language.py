"""The language and the letters of a question, where its words tell them for certain.

Asked in Russian about a table with Uzbek names, a model answered in Uzbek: it took the language of
what stood around the question. So the server names the language to it. Where the words do not tell
("top 5?"), nothing is named and the model decides by itself.
"""

import re

from dataanalix_engine.letters import fold

NAMES = {
    "uz": "Uzbek, in Latin letters",
    "uzc": "Uzbek, in Cyrillic letters",
    "ru": "Russian",
    "en": "English",
}
_WORD = re.compile(r"[^\W\d_]+(?:['’‘ʻʼ`-][^\W\d_]+)*")
_CYRILLIC = re.compile(r"[а-яёўқғҳ]", re.IGNORECASE)
# On a Russian keyboard, or in a hurry, "қанча" is typed "канча" and "кўп" is typed "куп".
_HURRIED = str.maketrans("qxo", "khu")


def _plain(word: str) -> str:
    return fold(word).translate(_HURRIED)


# The words that questions are made of, whatever they ask about. "Top" and "on" are left out: they
# are words of two languages.
_ENGLISH = frozenset(
    "the a an of is are was were be do did does what which who when where why how many much show"
    " give find list compare me us we our my by in for from to with and or per each every all most"
    " least best worst more less than total average number between last this".split()
)
_RUSSIAN = frozenset(
    "и в во на не что с со а по как но к из за от об для до при без между после или если это этот"
    " эта эти этого том то всё все всего всех был была было были будет будут есть нет сколько"
    " какой какая какое какие каких какую каком каким какими какого чем кто где когда почему"
    " который которая которые самый самая самое самые самых больше меньше лучше хуже покажи"
    " покажите найди найдите сравни сравните посчитай посчитайте выведи дай каждый каждого"
    " каждому мы я мне нас нам наш наши год года году месяц месяца месяце месяцам день дня дней"
    " дням неделю неделя неделе сегодня вчера средний средняя среднее среднем общая общий общее"
    " только ещё еще уже".split()
)
_UZBEK = frozenset(
    map(
        _plain,
        "va bu shu biz bizda bizning qancha qanchaga nechta necha qaysi qanday qanaqa nima nimalar"
        " kim qachon qayerda nega eng kop koproq kam kamroq hamma hammasi barcha jami umumiy har"
        " bir bilan uchun boyicha esa ham emas yoq bor bormi boldi bolgan boladi boldimi ekan edi"
        " oy oyda oyi oyida kun kuni kunda kuniga hafta haftada yil yilda bugun kecha otgan keyin"
        " oldin hozir ortacha korsat korsating solishtir hisobla sotildi sotilgan sotdik savdo"
        " yaxshi yomon ta yoki faqat lekin agar bering qildik qildi".split(),
    )
)
# "-chi" asks on ("oktyabrda-chi?"); the others end words and verbs in no other of these languages.
_UZBEK_END = re.compile(
    r"-chi$|(?:larning|larni|larda|lardan|gacha|dagi|yapti|yapmiz|dingiz|dilar|dimi)$"
)


def of(question: str) -> str | None:
    """A key of `NAMES`, or None when the words do not tell or tell different things."""
    found = dict.fromkeys(NAMES, 0)
    for word in _WORD.findall(question.casefold()):
        cyrillic = bool(_CYRILLIC.search(word))
        if _plain(word) in _UZBEK or _UZBEK_END.search(fold(word)):
            found["uzc" if cyrillic else "uz"] += 1
        elif word in _RUSSIAN:
            found["ru"] += 1
        elif word in _ENGLISH:
            found["en"] += 1
        elif cyrillic:  # letters that only one of the two alphabets has
            found["uzc"] += bool(re.search("[ўқғҳ]", word))
            found["ru"] += bool(re.search("[ыщ]", word))
    first, second = sorted(found, key=found.get, reverse=True)[:2]
    return first if found[first] > 2 * found[second] else None


def named(question: str, *others: str) -> str:
    """The language for the model, or how to tell it. `others` are asked where the question is too
    short to tell ("Samsung?"): the questions before it, or what was written about it."""
    if way := next(filter(None, map(of, (question, *others))), None):
        return NAMES[way]
    return (
        "the language and the letters of this QUESTION: Uzbek in Latin letters, Uzbek in Cyrillic"
        " letters, Russian or English"
    )
