"""One plain spelling for words written in any of Uzbek's alphabets, or in Russian.

"Do'kon", "Doʻkon", "Дўкон" and "Dökon" (the alphabet in force from 22 April 2027) all become
"dokon". For comparing words only: what people see keeps the letters it was written in.
"""

import re
import unicodedata

_LETTERS = dict(
    zip("абвгдезийклмнопрстуфхқғҳўэыöğı", "abvgdeziyklmnoprstufxqghoeiogi", strict=True)
)
_LETTERS |= {"ё": "yo", "ж": "j", "ц": "ts", "ч": "ch", "ш": "sh", "щ": "sh", "ю": "yu", "я": "ya"}
_LETTERS |= {"ş": "sh", "ç": "ch", "№": " no "}
_TABLE = str.maketrans(_LETTERS | dict.fromkeys("ъьʻʼ‘’'`´", ""))
_CAPITAL_INSIDE = re.compile(r"(?<=[a-zа-яё])(?=[A-ZА-ЯЁ])")
_NOT_WORD = re.compile(r"[^0-9a-z$€₽%]+")


def fold(text: str) -> str:
    plain = unicodedata.normalize("NFC", text).casefold().translate(_TABLE)
    if plain.isascii():
        return plain
    return "".join(c for c in unicodedata.normalize("NFKD", plain) if not unicodedata.combining(c))


_APOSTROPHES = str.maketrans(dict.fromkeys("ʻʼ‘’`´", "'"))


def same(name: str) -> str:
    """What is left of a name without its capitals, spaces and kinds of apostrophe: "Yogʻ " and
    "yog'" are one name, while "o't" and "ot" are two."""
    plain = unicodedata.normalize("NFC", name).translate(_APOSTROPHES)
    return " ".join(plain.split()).casefold()


def words(name: str) -> list[str]:
    """The words of a name: "Sotuv narxi", "sotuv_narxi" and "SotuvNarxi" have the same ones."""
    return [word for word in _NOT_WORD.split(fold(_CAPITAL_INSIDE.sub(" ", name))) if word]


def has(tokens: list[str], stems: frozenset[str]) -> bool:
    """Whether one of the words is one of `stems`. A stem of three letters or fewer must match
    whole; a longer one may have an ending or a beginning, as in "narxi" and "tannarx"."""
    return any(
        token == stem or (len(stem) > 3 and (token.startswith(stem) or token.endswith(stem)))
        for token in tokens
        for stem in stems
    )
