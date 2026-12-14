# MiniMax M3.1 Flash (превью): пять тестов / five tests

[Играть и скачать результаты (RU)](https://kostikoneuro.github.io/minimax-m3-1-flash-preview-solo/?lang=ru) · [Play the results (EN)](https://kostikoneuro.github.io/minimax-m3-1-flash-preview-solo/?lang=en)

[Смотреть ролик на YouTube](https://youtu.be/DrCsHhDu5fk) · [Watch the video (in Russian)](https://youtu.be/DrCsHhDu5fk)

Хомяк со штангой-семечкой, будильник Голдберга, хомяк Byte на рабочем столе, мини-гольф по рисунку от руки и 3D-клетка с хомяками. Пять заданий, по одному промпту, без правок. Всё, что работает в браузере, можно потыкать прямо здесь. Моя оценка 37/50.

| # | Тест / Test | Время | Токены | По API, оценка | Оценка |
|---|---|---:|---:|---:|---:|
| 01 | [Хомяк жмёт семечку / A hamster bench-pressing a seed](https://kostikoneuro.github.io/minimax-m3-1-flash-preview-solo/1-svg/?lang=ru) | 60:00 | 21,89 млн | ≈ $6,57 | 9/10 |
| 02 | [Будильник Голдберга / The Hamster Wake-Up Machine](https://kostikoneuro.github.io/minimax-m3-1-flash-preview-solo/2-goldberg/?lang=ru) | 47:03 | 16,99 млн | ≈ $4,99 | 4/10 |
| 03 | [Хомяк Byte на рабочем столе / Byte, the desktop hamster](https://kostikoneuro.github.io/minimax-m3-1-flash-preview-solo/3-desktop-pet/?lang=ru) | 60:05 | 21,54 млн | ≈ $6,30 | 8/10 |
| 04 | [Мини-гольф по рисунку / Mini golf from a sketch](https://kostikoneuro.github.io/minimax-m3-1-flash-preview-solo/4-minigolf/?lang=ru) | 16:54 | 6,42 млн | ≈ $1,95 | 10/10 |
| 05 | [Клетка с хомяками / Hamster Habitat](https://kostikoneuro.github.io/minimax-m3-1-flash-preview-solo/5-hamsters/?lang=ru) | 60:01 | 27,36 млн | ≈ $8,28 | 6/10 |
| | **Итого / Total** | **4:04** | **94 млн** | **≈ $28** | **37/50** |

Запускал превью MiniMax-M3.1-Flash-Preview через Claude Code CLI по API. Каждое задание - новая сессия, один длинный английский промпт без правок и подсказок. Пределы: 01-02 жёстко 60 минут, 03-05 - проверка на 40-й минуте, максимум 60. Официальной цены у превью нет, поэтому деньги посчитаны по прайсу MiniMax-M3 со скидкой −50%: $0,30 вход, $0,06 кэш, $1,20 выход за 1 млн токенов. Почти вся сумма - вход: кэш у перепродавца сработал только на 3,8%, и каждый шаг заново оплачивал весь контекст.

Файлы модели лежат без изменений: `1-svg/scene.svg`, `*/game/`, исходники питомца в `3-desktop-pet/source`. Питомец - программа для Windows, её можно только скачать: [byte-desktop-pet.zip](3-desktop-pet/byte-desktop-pet.zip). Промпты - в `*/prompt.en.md` (оригинал на английском). Matter.js (тест 02) и Three.js (тест 05) грузятся с CDN.

The model files are unchanged. The desktop pet is a Windows program and can only be downloaded. The prompts are in `*/prompt.en.md`.

[Telegram](https://t.me/kostik_neuro) · [YouTube](https://www.youtube.com/@kosti_neuro)

## License · Лицензия

© 2026 Ботанутый Костя. All rights reserved. Play and read the code freely; copying, re-uploading the games to other sites (Yandex Games, Poki, CrazyGames, itch.io…) or selling them needs written permission. Details and third-party licenses: [LICENSE](LICENSE). Original: https://rating.kostya.app

Играть и смотреть код можно; копировать, перезаливать игры на другие площадки и продавать — только с письменного разрешения. Подробно: [LICENSE](LICENSE).
