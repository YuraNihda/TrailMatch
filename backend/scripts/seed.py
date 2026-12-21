"""Seed the TrailMatch database with realistic, ML-ready data (development / test only).

    alembic upgrade head            # create the schema first (or pass --create-schema for a quick SQLite DB)
    python scripts/seed.py          # seed (refuses if already seeded)
    python scripts/seed.py --reset  # wipe ALL rows of the app tables, then seed again

What is created
* 8 guides, 31 published tours (+1 closed, +1 draft) across the 5 model categories
  (mountains, lakes, forests, waterfalls, culture) and the 4 model start cities
  (Київ, Львів, Івано-Франківськ, Чернівці); values stay inside the training ranges of model.joblib
  (price 600-9000 UAH, 1-5 days, difficulty 1-5) except a few long ridge traverses.
* 2 past + 3 upcoming departures per tour, priced per date.
* 1 admin, 2 managers, 24 tourists with quiz profiles (UserPreference + QuizSubmission for consenting users).
* Past confirmed bookings with payments and published reviews (ratings drive "popular"); upcoming bookings
  reduce free seats (feature `available_seats`).
* The 9-question quiz whose answers map 1:1 onto the model's user features.
* Unless --no-predictions: runs the local model for every consenting tourist (+ popular / similar) and stores
  the results in ml_prediction_logs / ml_prediction_items.
"""
from __future__ import annotations

import argparse
import random
import sys
from datetime import date, datetime, timedelta, timezone
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))  # make `app` importable from scripts/

from sqlalchemy import delete, func, select  # noqa: E402
from sqlalchemy.orm import Session, sessionmaker  # noqa: E402

from app.core.config import get_settings  # noqa: E402
from app.core.security import hash_password  # noqa: E402
from app.db.session import Base, get_engine  # noqa: E402
from app.models import (  # noqa: E402
    Booking, BookingStatus, Departure, DepartureStatus, Difficulty, Guide, MlModelVersion, MlPredictionItem,
    MlPredictionLog, Payment, PaymentStatus, QuizQuestion, QuizSubmission, Review, ReviewStatus, Role, Tour,
    TourStatus, User, UserPreference,
)

RNG = random.Random(2026)  # reproducible seed data
TODAY = date.today()
SEED_PASSWORD = "TrailMatch-dev-2026"  # dev only; printed at the end
DOMAIN = "example.com"  # reserved domain: realistic names, no real mailboxes


TOUR_IMG_DIR = Path(__file__).resolve().parents[2] / "frontend" / "public" / "img" / "tours"


def tour_photos(slug: str) -> list[str]:
    """Hero photo + optional gallery photo, generated per tour and served by the frontend as static files."""
    names = [f"{slug}.jpg", f"{slug}-2.jpg"]
    return [f"/img/tours/{n}" for n in names if (TOUR_IMG_DIR / n).exists()]


def unsplash(photo_id: str) -> str:
    return f"https://images.unsplash.com/{photo_id}?auto=format&fit=crop&q=80&w=1200"


PHOTOS = {
    "mountains": ["photo-1506905925346-21bda4d32df4", "photo-1486870591958-9b9d0d1dda99",
                  "photo-1454496522488-7a8e488e8606", "photo-1519681393784-d120267933ba",
                  "photo-1464822759023-fed622ff2c3b"],
    "lakes": ["photo-1501785888041-af3ef285b470", "photo-1469474968028-56623f02e42e"],
    "forests": ["photo-1500530855697-b586d89ba3ee", "photo-1472396961693-142e6e269027"],
    "waterfalls": ["photo-1501785888041-af3ef285b470", "photo-1472396961693-142e6e269027"],
    "culture": ["photo-1469474968028-56623f02e42e", "photo-1500530855697-b586d89ba3ee"],
}

# ------------------------------------------------------------------------------------------- guides
GUIDES = [
    ("taras", "Тарас Бойко", 12, "Головний гід Чорногори, сертифікований гірський рятувальник, понад 300 сходжень на Говерлу.",
     unsplash("photo-1500648767791-00dcc994a43e")),
    ("maria", "Марія Ткач", 8, "Закарпаття та Боржава. Фахівчиня з безпеки в горах і першої допомоги (WFR).",
     unsplash("photo-1494790108377-be9c29b29330")),
    ("oleh", "Олег Гнатюк", 15, "Складні хребтові маршрути, ночівлі в наметах, зимові сходження з інструктором.",
     unsplash("photo-1507003211169-0a1dd7228f2d")),
    ("nataliia", "Наталія Вербицька", 9, "Сколівські Бескиди та Львівщина. Краєзнавиця, проводить маршрути для родин з дітьми.", None),
    ("yurii", "Юрій Федорчук", 11, "Буковинські Карпати, Хотин і Поділля. Знає кожну стежку Путильщини.", None),
    ("stepan", "Степан Палійчук", 20, "Гуцул із Верховини, гід і знавець гуцульської культури, ремесел і кухні.", None),
    ("svitlana", "Світлана Дорошенко", 7, "Культурні та природні маршрути з Києва: Канів, Трахтемирів, Шацьк.", None),
    ("andrii", "Андрій Лук'янчук", 10, "Горгани та заповідник «Горгани»: кам'яні розсипи, кедрові ліси, орієнтування.", None),
]

INCLUDED = {
    1: ["Гід", "Трансфер від точки збору", "Страхування", "Аптечка групи"],
    2: ["Гід", "Трансфер", "Ночівля", "Сніданок і вечеря", "Страхування"],
    3: ["Гід", "Трансфер", "Ночівлі", "Групове спорядження (намети, пальники)", "Гаряче харчування", "Страхування"],
}
CHECKLIST = {
    "mountains": ["Трекінгові черевики", "Вітрівка та дощовик", "Термобілизна", "Трекінгові палиці", "Вода 1.5–2 л", "Ліхтарик"],
    "lakes": ["Зручне взуття", "Тепла кофта", "Дощовик", "Вода 1.5 л", "Сонцезахисний крем"],
    "forests": ["Зручне взуття", "Засіб від кліщів", "Дощовик", "Вода 1.5 л", "Перекус"],
    "waterfalls": ["Взуття з нековзкою підошвою", "Дощовик", "Вода 1 л", "Змінні шкарпетки"],
    "culture": ["Зручне взуття", "Головний убір", "Вода 1 л", "Готівка на вхідні квитки"],
}
DOCS = "Паспорт або ID-картка"
DOCS_BORDER = "Паспорт громадянина України (маршрут проходить прикордонною зоною), поліс страхування"

# ------------------------------------------------------------------------------------------- tours
# (slug, title, region, difficulty, difficulty_score, category, start_city, days, km, gain_m, max_alt_m,
#  base_price_uah, capacity, guide, accommodation, tags, description, [day titles], border_zone)
TOURS = [
    # ---- mountains
    ("hoverla-zaroslyak", "Говерла з Заросляка", "Чорногора", "moderate", 3, "mountains", "Івано-Франківськ",
     1, 12, 900, 2061, 1650, 14, "taras", "Без ночівлі", ["вершина", "однодений", "гори"],
     "Класичний підйом на найвищу вершину України (2061 м) зі старту біля бази «Заросляк». Стежка добре маркована, "
     "темп помірний, на вершині — панорама Чорногірського хребта.",
     ["Трансфер з Івано-Франківська, підйом на Говерлу, спуск до Заросляка"], False),
    ("petros-hoverla-2days", "Петрос і Говерла за два дні", "Чорногора", "hard", 4, "mountains", "Івано-Франківськ",
     2, 24, 1700, 2061, 3900, 10, "oleh", "Намети", ["вершини", "хребет", "намети"],
     "Дві найвищі вершини Чорногори з ночівлею в наметах на сідловині. Для тих, хто вже ходив одноденні походи.",
     ["Кваси — полонина Шешул — Петрос, ночівля під Петросом", "Говерла — спуск до Заросляка"], False),
    ("chornohora-ridge-pip-ivan", "Чорногірський хребет: Говерла — Піп Іван", "Чорногора", "hard", 4, "mountains",
     "Івано-Франківськ", 3, 34, 2100, 2061, 5600, 8, "oleh", "Намети", ["хребет", "намети", "обсерваторія"],
     "Повний траверс головного хребта Чорногори: Говерла, Бребенескул, Ребра, Піп Іван з обсерваторією «Білий слон».",
     ["Заросляк — Говерла — озеро Несамовите", "Туркул — Бребенескул — Гутин Томнатик",
      "Піп Іван Чорногірський — спуск у Дземброню"], True),
    ("parashka-skole", "Парашка: вершина Сколівських Бескидів", "Сколівські Бескиди", "easy", 2, "mountains",
     "Львів", 1, 15, 780, 1268, 1350, 16, "nataliia", "Без ночівлі", ["бескиди", "однодений", "новачкам"],
     "Найвища вершина Сколівських Бескидів із краєвидами на долину Опору. Ідеальний перший гірський похід зі Львова.",
     ["Трансфер у Коростів, підйом на Парашку, спуск до Сколе"], False),
    ("pikui-vododilnyi", "Пікуй — дах Вододільного хребта", "Бескиди", "easy", 2, "mountains", "Львів",
     1, 13, 650, 1408, 1500, 16, "nataliia", "Без ночівлі", ["бескиди", "однодений", "панорами"],
     "Найвища точка Львівщини з кам'яною пірамідою на вершині та видом на три області.",
     ["Трансфер у Біласовицю, підйом на Пікуй, обід на полонині"], False),
    ("tomnatyk-bukovyna", "Томнатик: Буковинські Карпати", "Буковинські Карпати", "moderate", 3, "mountains",
     "Чернівці", 1, 16, 900, 1565, 1600, 12, "yurii", "Без ночівлі", ["буковина", "однодений", "полонини"],
     "Підйом на найвищу вершину Буковинських Карпат через смерекові ліси та полонини Путильщини.",
     ["Трансфер з Чернівців до Путили, підйом на Томнатик"], False),
    ("khomiak-syniak", "Хом'як і Синяк", "Горгани", "moderate", 3, "mountains", "Івано-Франківськ",
     1, 13, 1000, 1665, 1250, 14, "andrii", "Без ночівлі", ["горгани", "кам'яні розсипи", "однодений"],
     "Дві вершини Горган зі старту в Поляниці: кам'яні розсипи, жереп і краєвиди на Чорногору.",
     ["Поляниця — Хом'як — Синяк — Микуличин"], False),
    ("dovbushanka-gorgany", "Довбушанка: кам'яні розсипи Горган", "Горгани", "moderate", 3, "mountains",
     "Івано-Франківськ", 2, 21, 1300, 1754, 2900, 12, "andrii", "Намети", ["горгани", "намети", "дикі гори"],
     "Найдикіша частина Карпат: маршрут на Довбушанку з ночівлею біля джерела під вершиною.",
     ["Бистриця — урочище Явірник — ночівля під Довбушанкою", "Довбушанка — Ведмежик — спуск"], False),
    ("pip-ivan-marmaroskyi", "Піп Іван Мармароський", "Мармароси", "hard", 4, "mountains", "Івано-Франківськ",
     2, 26, 1500, 1936, 4200, 10, "taras", "Намети", ["мармароси", "прикордоння", "вершина"],
     "Скелястий Мармароський масив уздовж кордону з Румунією, вершина Піп Іван і руїни австрійських укріплень.",
     ["Ділове — полонина Лисича — ночівля", "Піп Іван Мармароський — спуск у Ділове"], True),
    ("borzhava-stiy-gymba", "Полонина Боржава: Стій і Гимба", "Боржава", "easy", 2, "mountains", "Львів",
     2, 22, 900, 1681, 2700, 14, "maria", "Колиба", ["полонини", "вікенд", "чорниці"],
     "Безкінечні полонини Боржави з чорничниками: м'який рельєф і ночівля в колибі.",
     ["Пилипець — Гимба — ночівля в колибі", "Хребет Боржави — Стій — Воловець"], False),
    ("hoverla-from-kyiv", "Карпати з Києва: Говерла на вихідних", "Чорногора", "moderate", 3, "mountains", "Київ",
     3, 14, 1000, 2061, 4300, 16, "taras", "Хостел", ["вершина", "нічний потяг", "вікенд"],
     "Нічний потяг з Києва, сходження на Говерлу та вечір у Ворохті. Повертаємось у понеділок вранці.",
     ["Нічний потяг Київ — Ворохта", "Сходження на Говерлу", "Ворохта: Віадук, сувеніри, потяг додому"], False),
    ("svydovets-4days", "Свидовецький хребет: 4 дні з Києва", "Свидовець", "hard", 4, "mountains", "Київ",
     4, 42, 2300, 1883, 6900, 10, "oleh", "Намети", ["хребет", "озера", "намети"],
     "Чотириденний перехід Свидовцем: Близниця, озеро Ворожеська, полонини та ночівлі в наметах.",
     ["Потяг до Ясіні, підйом на хребет", "Близниця — озеро Ворожеська", "Хребет Свидовця", "Спуск у Лопухів, трансфер"], False),
    # ---- lakes
    ("synevyr-lake", "Озеро Синевир і Музей лісу", "Закарпаття", "easy", 1, "lakes", "Львів",
     2, 9, 250, 989, 3100, 15, "maria", "Хостел", ["озеро", "вікенд", "сімейний"],
     "«Морське око» Карпат: прогулянка навколо Синевиру, реабілітаційний центр бурого ведмедя та Музей лісу.",
     ["Трансфер, стежка навколо озера Синевир", "Центр бурого ведмедя, Музей лісу і сплаву"], False),
    ("nesamovyte-brebeneskul", "Несамовите і Бребенескул: високогірні озера", "Чорногора", "hard", 4, "lakes",
     "Івано-Франківськ", 3, 28, 1650, 2036, 4700, 8, "oleh", "Намети", ["озера", "високогір'я", "намети"],
     "Два найвищі озера України на висоті понад 1750 м: легендарне Несамовите і Бребенескул під Гутин Томнатиком.",
     ["Заросляк — озеро Несамовите", "Бребенескул, ночівля біля озера", "Спуск через Козьмещик"], True),
    ("shatsk-svitiaz", "Шацькі озера: Світязь пішки і на каяках", "Волинь", "easy", 1, "lakes", "Київ",
     3, 18, 60, 180, 3800, 18, "svitlana", "Глемпінг", ["озера", "каяки", "сімейний"],
     "Найглибше природне озеро України, екостежки Шацького нацпарку та вечірній каякінг на Світязі.",
     ["Потяг до Ковеля, трансфер, вечір біля Світязя", "Екостежка «Світязянка», каяки", "Озеро Пісочне, повернення"], False),
    ("maricheika-lake", "Озеро Марічейка", "Чивчини", "moderate", 3, "lakes", "Чернівці",
     2, 24, 1100, 1510, 3200, 12, "yurii", "Колиба", ["озеро", "гуцульщина", "полонини"],
     "Високогірне озеро в серці Гуцульщини з ночівлею в пастушій колибі та світанком над Чорногорою.",
     ["Шибене — полонина — озеро Марічейка", "Світанок над озером, спуск у Шибене"], True),
    # ---- forests
    ("uholka-beech-forest", "Угольсько-Широколужанський праліс (ЮНЕСКО)", "Закарпаття", "easy", 2, "forests",
     "Львів", 2, 17, 600, 1100, 3300, 14, "maria", "Гостьовий дім", ["праліс", "юнеско", "буки"],
     "Найбільший у Європі масив букових пралісів, об'єкт ЮНЕСКО. Карстова печера «Дружба» і вапнякові скелі.",
     ["Угольська стежка, вапнякова арка «Ворота»", "Широколужанський масив, повернення"], False),
    ("gorgany-reserve", "Заповідник «Горгани»: кедрові ліси", "Горгани", "moderate", 3, "forests",
     "Івано-Франківськ", 2, 20, 1100, 1580, 3000, 10, "andrii", "Намети", ["заповідник", "кедр", "дикі гори"],
     "Реліктові ліси сосни кедрової європейської та кам'яні розсипи природного заповідника «Горгани».",
     ["Осмолода — екостежка заповідника", "Гора Пікун, спуск через смерекові праліси"], False),
    ("trakhtemyriv-dnipro", "Трахтемирів: ліси над Дніпром", "Черкащина", "easy", 1, "forests", "Київ",
     1, 14, 250, 230, 1100, 18, "svitlana", "Без ночівлі", ["дніпро", "однодений", "історія"],
     "Заповідний півострів на Канівському водосховищі: дубові ліси, яри та козацькі городища.",
     ["Трансфер з Києва, Трахтемирівський півострів, пікнік над Дніпром"], False),
    ("tsetsyno-chernivtsi", "Цецино: букові ліси над Чернівцями", "Буковина", "easy", 1, "forests", "Чернівці",
     1, 12, 330, 537, 750, 20, "yurii", "Без ночівлі", ["буковина", "однодений", "фортеця"],
     "Легкий маршрут лісами гори Цецино до руїн середньовічної фортеці з краєвидом на Чернівці.",
     ["Старт з Чернівців, ліс Цецино, руїни фортеці"], False),
    # ---- waterfalls
    ("shypit-pylypets", "Водоспад Шипіт і Пилипець", "Закарпаття", "easy", 1, "waterfalls", "Львів",
     2, 10, 400, 900, 2400, 16, "maria", "Хостел", ["водоспад", "вікенд", "сімейний"],
     "Каскадний водоспад Шипіт, джерела Пилипця і вечір у закарпатському колорі.",
     ["Трансфер, водоспад Шипіт", "Прогулянка до оглядового майданчика над Пилипцем"], False),
    ("manyava-waterfall-skete", "Манявський водоспад і Скит Манявський", "Прикарпаття", "easy", 1, "waterfalls",
     "Івано-Франківськ", 1, 8, 250, 620, 900, 18, "stepan", "Без ночівлі", ["водоспад", "монастир", "однодений"],
     "Найвищий рівнинний водоспад Прикарпаття і монастир XVII століття — Скит Манявський.",
     ["Трансфер, Скит Манявський, стежка до водоспаду"], False),
    ("huk-putyla", "Водоспад Гук і Путильщина", "Буковинські Карпати", "easy", 2, "waterfalls", "Чернівці",
     1, 10, 350, 900, 1100, 16, "yurii", "Без ночівлі", ["водоспад", "буковина", "однодений"],
     "Великий Гук — один із найкрасивіших водоспадів Буковини, а дорогою — гуцульські села Путильщини.",
     ["Трансфер з Чернівців, стежка до водоспаду Гук, обід у садибі"], False),
    ("buky-canyon", "Буцький каньйон і пороги Гірського Тікичу", "Черкащина", "easy", 1, "waterfalls", "Київ",
     1, 9, 120, 200, 1250, 18, "svitlana", "Без ночівлі", ["каньйон", "пороги", "однодений"],
     "Гранітний каньйон віком понад 2 млрд років, пороги і водоспад на Гірському Тікичі.",
     ["Трансфер з Києва, стежка каньйоном, водоспад біля ГЕС"], False),
    ("dzhurynskyi-chervonohorod", "Джуринський водоспад і Червоногородський замок", "Тернопільщина", "easy", 1,
     "waterfalls", "Чернівці", 1, 7, 90, 300, 1150, 18, "yurii", "Без ночівлі", ["водоспад", "замок", "однодений"],
     "Найвищий рівнинний водоспад України (16 м) і руїни замку в каньйоні річки Джурин.",
     ["Трансфер, Червоногородський замок, водоспад, костел св. Станіслава"], False),
    ("yaremche-probiy", "Яремче: водоспад Пробій і Камінь Довбуша", "Прикарпаття", "easy", 1, "waterfalls",
     "Івано-Франківськ", 1, 9, 300, 700, 850, 20, "stepan", "Без ночівлі", ["водоспад", "однодений", "новачкам"],
     "Водоспад Пробій на Пруті, екостежка до Каменю Довбуша і гуцульський ринок сувенірів.",
     ["Трансфер, водоспад Пробій, екостежка Карпатського нацпарку"], False),
    # ---- culture
    ("tustan-urych", "Тустань: наскельна фортеця", "Сколівські Бескиди", "easy", 1, "culture", "Львів",
     1, 8, 200, 620, 950, 20, "nataliia", "Без ночівлі", ["фортеця", "історія", "однодений"],
     "Унікальна дерев'яно-скельна фортеця IX–XVI ст. в Уричі та пішохідна стежка скелями Тустані.",
     ["Трансфер, музей Тустані, стежка скелями, урочище Камінь"], False),
    ("kamianets-khotyn", "Кам'янець-Подільський і Хотинська фортеця", "Поділля", "easy", 1, "culture", "Чернівці",
     2, 14, 150, 280, 2600, 20, "yurii", "Готель", ["фортеця", "поділля", "історія"],
     "Дві найвідоміші фортеці України над Смотричем і Дністром, Старе місто Кам'янця та каньйон.",
     ["Хотинська фортеця, переїзд до Кам'янця", "Старе місто, Смотрицький каньйон, фортеця"], False),
    ("kaniv-taras-hill", "Канів: Тарасова гора", "Черкащина", "easy", 1, "culture", "Київ",
     1, 10, 180, 240, 1200, 20, "svitlana", "Без ночівлі", ["шевченко", "дніпро", "однодений"],
     "Шевченківський національний заповідник, Тарасова гора і стежки Канівських гір над Дніпром.",
     ["Трансфер, музей Шевченка, Канівські гори"], False),
    ("bakota-dnister", "Бакота: скельний монастир над Дністром", "Поділля", "easy", 2, "culture", "Чернівці",
     1, 13, 300, 280, 1300, 16, "yurii", "Без ночівлі", ["дністер", "монастир", "краєвиди"],
     "Печерний монастир XIII століття на схилах Білої гори з одним із найкращих краєвидів на Дністер.",
     ["Трансфер, Бакотський скельний монастир, Біла гора"], False),
    ("hutsul-kryvorivnia", "Гуцульщина: Криворівня і Верховина", "Гуцульщина", "easy", 2, "culture",
     "Івано-Франківськ", 2, 16, 700, 1200, 2800, 14, "stepan", "Садиба", ["гуцули", "культура", "кухня"],
     "Дерев'яні церкви, музей Франка в Криворівні, майстер-клас гуцульської кухні та прогулянка полониною.",
     ["Криворівня: церква, музей І. Франка", "Верховина, полонина Пушкар, бануш на вогні"], False),
]

CLOSED_TOUR = ("winter-hoverla", "Зимова Говерла з інструктором", "Чорногора", "hard", 4, "mountains",
               "Івано-Франківськ", 1, 12, 900, 2061, 2600, 8, "taras", "Без ночівлі", ["зима", "вершина"],
               "Зимове сходження з кішками та льодорубами під наглядом інструктора.",
               ["Сходження на Говерлу взимку"], False)
DRAFT_TOUR = ("pidpolozzia-hutsul-easter", "Великдень на Гуцульщині", "Гуцульщина", "easy", 1, "culture",
              "Івано-Франківськ", 3, 15, 400, 900, 4200, 14, "stepan", "Садиба", ["свята", "традиції"],
              "Писанки, гаївки та великодня служба в дерев'яній церкві — маршрут у підготовці.",
              ["Приїзд", "Великдень", "Повернення"], False)

# ------------------------------------------------------------------------------------------- users
STAFF = [
    ("Олександр Мельник", "oleksandr.melnyk", Role.admin, "+380672345671"),
    ("Ірина Гнатюк", "iryna.hnatiuk", Role.manager, "+380503216548"),
    ("Андрій Петрук", "andrii.petruk", Role.manager, "+380937654120"),
]

# full_name, email login, phone, experience, budget, start city, interests, days, max_km, group, overnight,
# consent, travel window (days from today) or None
TOURISTS = [
    ("Олена Коваленко", "olena.kovalenko", "+380671112233", "beginner", 2500, "Львів", ["lakes", "forests"], 2, 15, 2, "yes", True, (5, 70)),
    ("Максим Шевчук", "maksym.shevchuk", "+380502223344", "advanced", 7000, "Івано-Франківськ", ["mountains"], 3, 30, 1, "yes", True, None),
    ("Анастасія Бондар", "anastasiia.bondar", "+380633334455", "intermediate", 4500, "Київ", ["mountains", "lakes"], 3, 20, 2, "any", True, (7, 90)),
    ("Дмитро Ткаченко", "dmytro.tkachenko", "+380964445566", "beginner", 1500, "Київ", ["culture", "waterfalls"], 1, 12, 3, "no", True, None),
    ("Софія Кравчук", "sofiia.kravchuk", "+380975556677", "intermediate", 3500, "Львів", ["mountains", "waterfalls"], 2, 22, 2, "any", True, None),
    ("Тарас Мороз", "taras.moroz", "+380686667788", "advanced", 6000, "Київ", ["mountains", "lakes"], 4, 28, 2, "yes", True, (10, 100)),
    ("Юлія Олійник", "yuliia.oliinyk", "+380507778899", "beginner", 1200, "Чернівці", ["forests", "culture"], 1, 14, 1, "no", True, None),
    ("Богдан Литвиненко", "bohdan.lytvynenko", "+380938889900", "intermediate", 3000, "Івано-Франківськ", ["forests", "mountains"], 2, 20, 4, "yes", True, None),
    ("Катерина Савчук", "kateryna.savchuk", "+380679990011", "beginner", 3500, "Київ", ["lakes"], 3, 18, 4, "any", True, None),
    ("Назар Іваницький", "nazar.ivanytskyi", "+380661231234", "advanced", 5000, "Львів", ["mountains"], 2, 25, 1, "yes", True, None),
    ("Марта Федорович", "marta.fedorovych", "+380734564567", "beginner", 1000, "Львів", ["culture"], 1, 10, 2, "no", True, None),
    ("Ярослав Гуменюк", "yaroslav.humeniuk", "+380987897890", "intermediate", 2000, "Чернівці", ["mountains", "waterfalls"], 1, 18, 2, "no", True, None),
    ("Вікторія Руденко", "viktoriia.rudenko", "+380503214321", "beginner", 1400, "Київ", ["waterfalls", "forests"], 1, 12, 2, "no", True, None),
    ("Остап Дячук", "ostap.diachuk", "+380676547654", "advanced", 4500, "Івано-Франківськ", ["lakes", "mountains"], 3, 30, 2, "yes", True, (14, 75)),
    ("Ганна Поліщук", "hanna.polishchuk", "+380639879876", "intermediate", 2800, "Чернівці", ["culture", "lakes"], 2, 16, 2, "any", True, None),
    ("Роман Кушнір", "roman.kushnir", "+380951472583", "intermediate", 3300, "Львів", ["forests"], 2, 20, 3, "yes", True, None),
    ("Дарина Марченко", "daryna.marchenko", "+380682583691", "beginner", 1300, "Івано-Франківськ", ["waterfalls"], 1, 10, 2, "no", True, None),
    ("Василь Гоцуляк", "vasyl.hotsuliak", "+380503692581", "advanced", 3000, "Чернівці", ["mountains"], 1, 20, 1, "any", True, None),
    ("Ілля Захарченко", "illia.zakharchenko", "+380931593572", "intermediate", 5000, "Київ", ["culture", "mountains"], 3, 16, 1, "any", False, None),
    ("Христина Лесів", "khrystyna.lesiv", "+380677531594", "beginner", 2700, "Львів", ["lakes", "waterfalls"], 2, 12, 2, "yes", True, None),
    ("Михайло Остапчук", "mykhailo.ostapchuk", "+380669517534", "intermediate", 2600, "Івано-Франківськ", ["culture", "forests"], 2, 16, 5, "any", False, None),
    ("Аліна Семенюк", "alina.semeniuk", "+380989513574", "beginner", 1800, "Чернівці", ["waterfalls", "culture"], 1, 10, 3, "no", True, None),
    ("Петро Яковенко", "petro.yakovenko", "+380507418529", "advanced", 8000, "Київ", ["mountains"], 4, 30, 2, "yes", True, None),
    ("Ірина Ковальчук", "iryna.kovalchuk", "+380638529637", "intermediate", 2200, "Львів", ["mountains", "culture"], 1, 16, 2, "no", False, None),
]

REVIEWS = {
    "mountains": [
        (5, "Підйом був складніший, ніж я думала, але гід тримав чудовий темп. Панорама з вершини варта кожного кроку."),
        (5, "Прекрасна організація: трансфер вчасно, інструктаж з безпеки перед стартом, на хребті ніхто не відстав."),
        (4, "На спуску зіпсувалась погода, але гід швидко змінив маршрут. Відчували себе в безпеці."),
        (5, "Ночівля в наметах під зорями — найкраще, що було цього літа. Дякуємо за гарячий куліш!"),
    ],
    "lakes": [
        (5, "Озеро неймовірне зранку, коли ще немає туристів. Радимо брати теплу кофту навіть улітку."),
        (4, "Спокійний темп, багато зупинок для фото. Ночівля чиста й тепла, сніданок смачний."),
        (5, "Вода крижана, але краєвиди — як з листівки. Гід розповідав легенди про озеро."),
    ],
    "forests": [
        (5, "Пралісові буки — це щось неймовірне. Гід знав кожне дерево й багато розповідав про заповідник."),
        (4, "Тихо, затишно, дорогою багато грибів. Ідеально, щоб перезавантажитись після міста."),
    ],
    "waterfalls": [
        (5, "Короткий і легкий маршрут, підійшов навіть нашій дев'ятирічній доньці."),
        (4, "Після дощів водоспад дуже повноводний, видовищно! Взуття з хорошою підошвою обов'язкове."),
    ],
    "culture": [
        (5, "Дуже цікава екскурсійна частина, гід — справжній історик. Фортеця вражає."),
        (5, "Поєднання легкої прогулянки та історії — саме те, що шукали на вихідні."),
    ],
    "_mixed": [
        (3, "Маршрут гарний, але група була завелика, на зупинках доводилось довго чекати."),
        (3, "Трансфер затримався на годину, через це скоротили час на вершині. Сам маршрут сподобався."),
    ],
}

QUIZ = [
    dict(position=1, key="experience", kind="choice", text="Який у вас досвід походів?",
         options=[{"value": "beginner", "label": "Початківець — ходив(-ла) у парки чи на легкі стежки"},
                  {"value": "intermediate", "label": "Середній — були одноденні походи в гори"},
                  {"value": "advanced", "label": "Досвідчений — багатоденні маршрути з наметом"}]),
    dict(position=2, key="budget", kind="number", text="Який ваш бюджет на одну людину, ₴?"),
    dict(position=3, key="departure_city", kind="choice", text="Звідки вам зручно вирушати?",
         options=[{"value": c, "label": c} for c in ("Київ", "Львів", "Івано-Франківськ", "Чернівці")]),
    dict(position=4, key="travel_dates", kind="date_range", text="Коли хочете поїхати? Вкажіть період"),
    dict(position=5, key="duration_days", kind="number", text="Скільки днів триватиме ідеальний похід?"),
    dict(position=6, key="interests", kind="multi_choice", text="Що вас надихає найбільше?",
         options=[{"value": "mountains", "label": "Гори та вершини"}, {"value": "lakes", "label": "Озера"},
                  {"value": "forests", "label": "Ліси та заповідники"}, {"value": "waterfalls", "label": "Водоспади"},
                  {"value": "culture", "label": "Культура та історія"}]),
    dict(position=7, key="max_distance_km", kind="number", text="Яку максимальну відстань готові пройти за маршрут, км?"),
    dict(position=8, key="accommodation", kind="choice", text="Ночівля в поході?",
         options=[{"value": "yes", "label": "Так, з ночівлею"}, {"value": "no", "label": "Ні, лише одноденні"},
                  {"value": "any", "label": "Неважливо"}]),
    dict(position=9, key="group_size", kind="number", text="Скільки людей поїде разом із вами?"),
]


MEET = {
    "Київ": "залізничного вокзалу (головний вхід)",
    "Львів": "залізничного вокзалу (головний вхід)",
    "Івано-Франківськ": "залізничного вокзалу (площа Вокзальна)",
    "Чернівці": "залізничного вокзалу (головний вхід)",
}


def meeting_point(city: str, days: int) -> str:
    return f"Біля {MEET[city]}, {city}, збір о {'06:00' if days > 1 else '06:30'}, виїзд о {'06:20' if days > 1 else '06:45'}"


def day_text(i: int, n: int, km: int, gain: int, city: str, acc: str, category: str) -> str:
    km_d = max(1, round(km / n))
    gain_d = int(round(gain / n, -1))
    hours = max(1.5, round((km_d / 3.5 + gain_d / 450) * 2) / 2)
    hrs = f"{hours:g}".replace(".", ",")
    parts = []
    if i == 1:
        parts.append(f"Збір у {city}, інструктаж гіда і перевірка спорядження.")
    if category == "culture":
        parts.append(f"Пішохідна частина близько {km_d} км, екскурсії в супроводі гіда, загалом близько {hrs} год.")
    else:
        parts.append(f"Орієнтовно {km_d} км і {gain_d} м набору висоти, близько {hrs} год у русі без урахування привалів.")
    parts.append("Обід на маршруті: беріть із собою перекус і воду.")
    if i < n:
        parts.append(f"Ночівля: {acc.lower()}.")
    else:
        parts.append(f"Повернення в {city} орієнтовно о 19:00-21:00.")
    return " ".join(parts)


# ------------------------------------------------------------------------------------------- helpers
def next_weekday(d: date, weekday: int) -> date:
    return d + timedelta(days=(weekday - d.weekday()) % 7)


def round50(v: float) -> int:
    return int(round(v / 50.0) * 50)


def make_tour(row: tuple, author: User, status: TourStatus) -> tuple[Tour, str]:
    (slug, title, region, difficulty, score, category, city, days, km, gain, alt, price, cap, guide, accommodation,
     tags, description, program, border) = row
    tour = Tour(
        slug=slug, title=title, region=region, description=description, difficulty=Difficulty(difficulty),
        difficulty_score=score, duration_days=days, distance_km=km, elevation_gain_m=gain, max_altitude_m=alt,
        program=[{"day": i, "title": t, "description": day_text(i, len(program), km, gain, city, accommodation, category)}
                 for i, t in enumerate(program, start=1)],
        required_documents=DOCS_BORDER if border else DOCS,
        included=INCLUDED[min(days, 3)] if accommodation != "Без ночівлі" else INCLUDED[1],
        checklist=CHECKLIST[category], photo_urls=tour_photos(slug) or [unsplash(RNG.choice(PHOTOS[category]))], tags=tags,
        category=category, departure_city=city, accommodation=accommodation, status=status,
        closed_reason="Лавинна небезпека: маршрут закрито до весни за рекомендацією ДСНС" if status == TourStatus.closed else None,
        created_by=author.id,
    )
    return tour, guide


def departure_dates(i: int, days: int) -> tuple[list[date], list[date]]:
    """Weekend starts for short tours, Thursday starts for 3+ days; 2 past + 3 upcoming departures."""
    weekday = 5 if days <= 2 else 3  # Saturday / Thursday
    past = [next_weekday(TODAY - timedelta(days=84 - (i % 5) * 3), weekday),
            next_weekday(TODAY - timedelta(days=45 - (i % 4) * 3), weekday)]
    first = TODAY + timedelta(days=6 + (i % 3) * 7)
    future = [next_weekday(first + timedelta(days=21 * k), weekday) for k in range(3)]
    return past, future


def wipe(db: Session) -> None:
    for model in (MlPredictionItem, MlPredictionLog, MlModelVersion, UserPreference, QuizSubmission, Review,
                  Payment, Booking, Departure, Tour, Guide, QuizQuestion, User):
        db.execute(delete(model))
    db.commit()


# ------------------------------------------------------------------------------------------- seeding
def seed(db: Session, with_predictions: bool) -> None:
    pw = hash_password(SEED_PASSWORD)

    # users
    staff: dict[str, User] = {}
    for name, login, role, phone in STAFF:
        u = User(email=f"{login}@{DOMAIN}", full_name=name, phone=phone, role=role, password_hash=pw,
                 personalization_consent=False)
        db.add(u)
        staff[login] = u
    tourists: list[tuple[User, tuple]] = []
    for row in TOURISTS:
        name, login, phone, *_rest = row
        consent = row[11]
        u = User(email=f"{login}@{DOMAIN}", full_name=name, phone=phone, role=Role.tourist, password_hash=pw,
                 personalization_consent=consent,
                 created_at=datetime.now(timezone.utc) - timedelta(days=RNG.randint(20, 400)))
        db.add(u)
        tourists.append((u, row))
    db.flush()

    # guides
    guide_ids: dict[str, int] = {}
    for key, name, years, bio, photo in GUIDES:
        g = Guide(name=name, experience_years=years, bio=bio, photo_url=photo)
        db.add(g)
        db.flush()
        guide_ids[key] = g.id

    # tours + departures
    managers = [staff["iryna.hnatiuk"], staff["andrii.petruk"]]
    tours: list[tuple[Tour, tuple]] = []
    past_deps: list[tuple[Departure, Tour, str]] = []
    future_deps: list[tuple[Departure, Tour]] = []
    for i, row in enumerate(TOURS):
        tour, guide_key = make_tour(row, managers[i % 2], TourStatus.published)
        db.add(tour)
        db.flush()
        tours.append((tour, row))
        past, future = departure_dates(i, tour.duration_days)
        base = row[11]
        for d in past:
            dep = Departure(tour_id=tour.id, guide_id=guide_ids[guide_key], start_date=d,
                            price_uah=round50(base * RNG.uniform(0.93, 1.0)), capacity=row[12],
                            meeting_point=meeting_point(row[6], row[7]))
            db.add(dep)
            past_deps.append((dep, tour, row[5]))
        for k, d in enumerate(future):
            dep = Departure(tour_id=tour.id, guide_id=guide_ids[guide_key], start_date=d,
                            price_uah=round50(base * (1.0, 1.0, 1.06)[k] * RNG.uniform(0.97, 1.03)),
                            capacity=row[12], meeting_point=meeting_point(row[6], row[7]),
                            status=DepartureStatus.cancelled if (i == 7 and k == 2) else DepartureStatus.open)
            db.add(dep)
            future_deps.append((dep, tour))
    for row, status in ((CLOSED_TOUR, TourStatus.closed), (DRAFT_TOUR, TourStatus.draft)):
        tour, guide_key = make_tour(row, managers[0], status)
        db.add(tour)
        db.flush()
        db.add(Departure(tour_id=tour.id, guide_id=guide_ids[guide_key], start_date=TODAY + timedelta(days=60),
                         price_uah=row[11], capacity=row[12],
                         meeting_point=meeting_point(row[6], row[7])))
    db.flush()

    # past bookings -> payments -> reviews (history + social proof)
    n_book = n_rev = 0
    tourist_users = [u for u, _ in tourists]
    for dep, tour, category in past_deps:
        seats = dep.capacity
        for user in RNG.sample(tourist_users, k=RNG.randint(2, 5)):
            people = RNG.choice((1, 1, 2, 2, 3))
            if people > seats:
                break
            seats -= people
            created = datetime.combine(dep.start_date - timedelta(days=RNG.randint(5, 30)), datetime.min.time(),
                                       tzinfo=timezone.utc)
            b = Booking(user_id=user.id, departure_id=dep.id, participants=people, status=BookingStatus.confirmed,
                        total_uah=dep.price_uah * people, created_at=created)
            db.add(b)
            db.flush()
            db.add(Payment(booking_id=b.id, provider="mock", external_id=f"seed-{b.id.hex[:12]}",
                           amount_uah=b.total_uah, status=PaymentStatus.succeeded, created_at=created))
            n_book += 1
            finished = dep.start_date + timedelta(days=tour.duration_days)
            if finished <= TODAY and RNG.random() < 0.65:
                pool = REVIEWS[category] if RNG.random() > 0.12 else REVIEWS["_mixed"]
                rating, text = RNG.choice(pool)
                db.add(Review(tour_id=tour.id, user_id=user.id, booking_id=b.id, rating=rating, text=text,
                              status=ReviewStatus.published,
                              created_at=datetime.combine(finished + timedelta(days=RNG.randint(1, 6)),
                                                          datetime.min.time(), tzinfo=timezone.utc)))
                n_rev += 1

    # upcoming bookings: some departures fill up (model feature `available_seats`)
    for dep, tour in future_deps:
        if dep.status != DepartureStatus.open or RNG.random() < 0.35:
            continue
        target = RNG.randint(1, max(dep.capacity - 2, 1))
        for user in RNG.sample(tourist_users, k=len(tourist_users)):
            if target <= 0:
                break
            people = min(RNG.choice((1, 2, 2, 3)), target)
            target -= people
            b = Booking(user_id=user.id, departure_id=dep.id, participants=people, status=BookingStatus.confirmed,
                        total_uah=dep.price_uah * people)
            db.add(b)
            db.flush()
            db.add(Payment(booking_id=b.id, provider="mock", external_id=f"seed-{b.id.hex[:12]}",
                           amount_uah=b.total_uah, status=PaymentStatus.succeeded))
            n_book += 1

    # abandoned checkouts: expired holds (no payment) make the booking funnel realistic
    db.flush()
    taken_pairs = {(b.user_id, b.departure_id) for b in db.scalars(select(Booking))}
    open_future = [d for d, _ in future_deps if d.status == DepartureStatus.open]
    n_expired = 0
    for dep in RNG.sample(open_future, k=min(14, len(open_future))):
        user = RNG.choice(tourist_users)
        if (user.id, dep.id) in taken_pairs:
            continue
        taken_pairs.add((user.id, dep.id))
        people = RNG.choice((1, 2))
        db.add(Booking(user_id=user.id, departure_id=dep.id, participants=people, status=BookingStatus.expired,
                       total_uah=dep.price_uah * people, hold_expires_at=datetime.now(timezone.utc) - timedelta(hours=RNG.randint(2, 60)),
                       created_at=datetime.now(timezone.utc) - timedelta(hours=RNG.randint(3, 61))))
        n_expired += 1

    # quiz
    for q in QUIZ:
        db.add(QuizQuestion(position=q["position"], key=q["key"], kind=q["kind"], text=q["text"],
                            options=q.get("options", [])))
    db.commit()

    # quiz submissions + structured preferences (only with consent, T-07)
    from app.services.ml_logging import upsert_preferences
    from app.services.quiz import build_profile

    profiles = []
    for user, row in tourists:
        (_n, _l, _p, exp, budget, city, interests, days, max_km, group, overnight, consent, window) = row
        answers = {"departure_city": city, "interests": ",".join(interests), "duration_days": str(days),
                   "max_distance_km": str(max_km), "accommodation": overnight, "group_size": str(group)}
        if window:
            answers["travel_dates"] = f"{TODAY + timedelta(days=window[0])}/{TODAY + timedelta(days=window[1])}"
        profile = build_profile(db, exp, budget, answers)  # validates the seed against the quiz definition
        profiles.append((user, profile))
        if consent:
            db.add(QuizSubmission(user_id=user.id, experience_level=exp, budget_max_uah=budget, answers=answers))
            upsert_preferences(db, user, profile)
    db.commit()

    print(f"users: {len(STAFF)} staff + {len(TOURISTS)} tourists | guides: {len(GUIDES)} | "
          f"tours: {len(TOURS)} published + 1 closed + 1 draft | departures: {len(past_deps) + len(future_deps) + 2}")
    print(f"bookings: {n_book} | reviews: {n_rev} | quiz questions: {len(QUIZ)}")

    if with_predictions:
        run_predictions(db, profiles, [t for t, _ in tours])


def run_predictions(db: Session, profiles: list, tours: list[Tour]) -> None:
    """Runs model.joblib on the seeded records and stores ml_prediction_logs (proves the data is model-valid)."""
    from app.services import recommendations
    from app.services.recommendations import load_local_provider

    engine = load_local_provider()
    print(f"\nmodel {engine.info.version} ({engine.info.algorithm}) — top match per tourist:")
    for user, profile in profiles:
        out = recommendations.recommend_for_profile(db, profile, user, provider=engine)
        top = out.items[0] if out.items else None
        label = f"{top.card.tour_title} ({top.score:.2f}, {top.card.start_date:%d.%m})" if top else "— немає збігів"
        print(f"  {user.full_name:<22} {profile.experience_level:<12} → {label}")
    recommendations.popular_tours(db, provider=engine)
    for tour in tours[:5]:
        recommendations.similar_tours(db, tour.id, provider=engine)
    n = db.scalar(select(func.count()).select_from(MlPredictionLog)) or 0
    print(f"prediction logs stored: {n}")


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--reset", action="store_true", help="delete ALL rows of the app tables before seeding")
    ap.add_argument("--create-schema", action="store_true",
                    help="create missing tables with SQLAlchemy (quick local SQLite; prefer `alembic upgrade head`)")
    ap.add_argument("--no-predictions", action="store_true", help="skip running the ML model on seeded data")
    args = ap.parse_args()

    if get_settings().environment not in ("development", "test"):
        print("Refusing to seed outside ENVIRONMENT=development/test.")
        return 2
    engine = get_engine()
    if args.create_schema:
        Base.metadata.create_all(engine)
    with sessionmaker(bind=engine, expire_on_commit=False)() as db:
        if args.reset:
            wipe(db)
        elif db.scalar(select(User.id).where(User.email == f"{TOURISTS[0][1]}@{DOMAIN}")):
            print("Database is already seeded. Re-run with --reset to wipe and seed again.")
            return 1
        seed(db, with_predictions=not args.no_predictions)
    print(f"\nlogins (password for all: {SEED_PASSWORD}):")
    print(f"  admin:   {STAFF[0][1]}@{DOMAIN}\n  manager: {STAFF[1][1]}@{DOMAIN}\n  tourist: {TOURISTS[0][1]}@{DOMAIN}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
