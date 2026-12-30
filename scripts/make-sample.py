"""Makes the sample shop that a visitor can look at before bringing a file of their own.

Everything in it is invented: the goods, the branches, the prices, every sale. The three files
hold the same sales with the names in Uzbek, Russian and English. They are read exactly like any
other file, so what the sample shows is what the product really does. The first page of the site
shows the desk of this shop: its answers are written here too, by the same code that answers a
signed-in owner. Run from the repository:

    services/api/.venv/Scripts/python.exe scripts/make-sample.py
"""

import csv
import datetime as dt
import json
import random
import sys
import tempfile
from pathlib import Path
from uuid import UUID

ROOT = Path(__file__).parent.parent
sys.path.insert(0, str(ROOT / "services" / "api"))
TARGET = ROOT / "apps" / "web" / "public"
DESKS = ROOT / "apps" / "web" / "src" / "components" / "desk" / "sample"
PERIODS = (1, 7, 30, 90, None)
FIRST, LAST = dt.date(2026, 6, 28), dt.date(2026, 12, 24)
LANGUAGES = ("uz", "ru", "en")

HEAD = {
    "uz": ["Sana", "Chek", "Mahsulot", "Toifa", "Filial", "To'lov turi", "Soni", "Narxi", "Summa",
           "Tannarxi"],
    "ru": ["Дата", "Чек", "Товар", "Категория", "Филиал", "Способ оплаты", "Количество", "Цена",
           "Сумма", "Себестоимость"],
    "en": ["Date", "Receipt", "Product", "Category", "Branch", "Payment method", "Quantity",
           "Price", "Amount", "Unit cost"],
}  # fmt: skip
CLOTHES, SHOES, HOME, GIFTS = (
    ("Kiyim", "Одежда", "Clothes"),
    ("Poyabzal", "Обувь", "Shoes"),
    ("Uy uchun", "Для дома", "Home"),
    ("Sovg'alar", "Подарки", "Gifts"),
)
# names, category, price, cost, how often it is bought, how that changes over the half year
GOODS = [
    (("Futbolka", "Футболка", "T-shirt"), CLOTHES, 89_000, 52_000, 12, -0.5),
    (("Jinsi shim", "Джинсы", "Jeans"), CLOTHES, 249_000, 155_000, 9, 0.1),
    (("Kurtka", "Куртка", "Jacket"), CLOTHES, 620_000, 405_000, 4, 1.6),
    (("Sviter", "Свитер", "Sweater"), CLOTHES, 199_000, 118_000, 5, 1.5),
    (("Ko'ylak", "Платье", "Dress"), CLOTHES, 310_000, 188_000, 6, 0.0),
    (("Krossovka", "Кроссовки", "Sneakers"), SHOES, 459_000, 312_000, 7, 0.2),
    (("Etik", "Ботинки", "Boots"), SHOES, 690_000, 468_000, 2, 1.9),
    (("Shippak", "Сланцы", "Slippers"), SHOES, 59_000, 33_000, 6, -1.0),
    (("Sochiq", "Полотенце", "Towel"), HOME, 45_000, 26_000, 8, 0.1),
    (("Choyshab", "Постельное бельё", "Bed linen"), HOME, 275_000, 181_000, 4, 0.3),
    (("Piyola to'plami", "Набор пиал", "Set of cups"), HOME, 129_000, 74_000, 4, 0.2),
    (("Atir", "Духи", "Perfume"), GIFTS, 389_000, 266_000, 4, 0.4),
    (("Sumka", "Сумка", "Bag"), GIFTS, 340_000, 214_000, 5, 0.1),
    (("Qo'l soati", "Наручные часы", "Watch"), GIFTS, 545_000, 398_000, 2, 0.0),
    # Sold for less than it cost, to be rid of it.
    (("Soyabon", "Зонт", "Umbrella"), GIFTS, 65_000, 78_000, 3, 0.3),
]  # fmt: skip
STOPPED = {"Soyabon": dt.date(2026, 12, 24), "Shippak": dt.date(2026, 10, 9),
           "Piyola to'plami": dt.date(2026, 11, 12)}  # fmt: skip
BRANCHES = [(("Chilonzor", "Чиланзар", "Chilonzor"), 6),
            (("Yunusobod", "Юнусабад", "Yunusobod"), 4),
            (("Onlayn", "Онлайн", "Online"), 2)]  # fmt: skip
PAYMENTS = [(("Karta", "Карта", "Card"), 6), (("Naqd", "Наличные", "Cash"), 4),
            (("O'tkazma", "Перевод", "Transfer"), 1)]  # fmt: skip
WEEKDAYS = [0.75, 0.7, 0.85, 0.9, 1.15, 1.7, 1.45]


def sales() -> list[tuple]:
    chance, rows, receipt = random.Random(20261227), [], 1000
    length = (LAST - FIRST).days
    pick = lambda options: chance.choices([o[0] for o in options], [o[1] for o in options])[0]  # noqa: E731
    for n in range(length + 1):
        day, age = FIRST + dt.timedelta(n), n / length
        busy = WEEKDAYS[day.weekday()] * (0.95 + 0.25 * age)
        if day == dt.date(2026, 11, 7):  # the electricity was off for most of the day
            busy = 0.12
        for _ in range(max(1, round(chance.gauss(5.2, 1.1) * busy))):
            receipt += 1
            branch, payment = pick(BRANCHES), pick(PAYMENTS)
            weights = [max(0.0, g[4] * (1 + g[5] * (age - 0.35))) for g in GOODS]
            taken = chance.choices(GOODS, weights, k=chance.choice((1, 1, 2, 2, 3)))
            for name, category, price, cost, *_ in taken:
                if day > STOPPED.get(name[0], LAST):
                    continue
                count = chance.choice((1, 1, 1, 2)) if price < 300_000 else 1
                rows.append((day, receipt, name, category, branch, payment, count, price, cost))
    return rows


def desk(file: Path, days: int | None) -> dict:
    """What the site itself says about the file, for the page that visitors see first."""
    from dataanalix_engine import analytics

    from app.dashboard import service
    from app.preview import index
    from app.schemas.dashboard import Dashboard, DashboardRequest

    with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as folder:
        target = Path(folder) / "index.sqlite"
        index.build(file, "csv", target)
        service.indexed = lambda *_: (target, None)
        made = service.make(
            None, None, {"id": "sample", "content_sha256": file.name}, DashboardRequest(days=days),
            analytics.Limits(), service.Memory(), seconds=60,
        )  # fmt: skip
    assert made["complete"] and set(made["checks"]) >= {"verified"}, made
    return Dashboard(dataset_id=UUID(int=0), **made).model_dump(mode="json", exclude_none=True)


def shorter(value):
    """Prices without the noise of floating point, so that the page stays light."""
    if isinstance(value, float):
        return round(value, 2)
    if isinstance(value, dict):
        return {key: shorter(each) for key, each in value.items()}
    return [shorter(each) for each in value] if isinstance(value, list) else value


def main() -> None:
    made = sales()
    for at, language in enumerate(LANGUAGES):
        with open(TARGET / f"sample-{language}.csv", "w", encoding="utf-8", newline="") as file:
            write = csv.writer(file, delimiter=";", lineterminator="\n")
            write.writerow(HEAD[language])
            for day, receipt, name, category, branch, payment, count, price, cost in made:
                write.writerow([
                    day.strftime("%d.%m.%Y"), receipt, name[at], category[at], branch[at],
                    payment[at], count, price, price * count, cost,
                ])  # fmt: skip
        sample = TARGET / f"sample-{language}.csv"
        answers = {str(days or "all"): desk(sample, days) for days in PERIODS}
        text = json.dumps(shorter(answers), ensure_ascii=False, separators=(",", ":"))
        (DESKS / f"{language}.json").write_text(text + "\n", encoding="utf-8", newline="\n")
    print(len(made), "rows")


if __name__ == "__main__":
    main()
