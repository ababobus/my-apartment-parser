from bs4 import BeautifulSoup

with open("debug.html", "r", encoding="utf-8") as f:
    soup = BeautifulSoup(f.read(), "html.parser")

# Ищем любой текстовый элемент, содержащий "ПИК"
target = soup.find(string=lambda text: text and "ПИК" in text)

if target:
    print("Найдено совпадение:", target.strip())
    # Поднимаемся на 4 уровня вверх по родительским тегам, чтобы увидеть карточку строки целиком
    parent = target.parent
    for level in range(1, 6):
        if parent:
            print(f"\n--- Уровень {level}: тег <{parent.name}>, классы: {parent.get('class')} ---")
            # Выводим первые 300 символов текста внутри этого блока
            print("Текст внутри:", " | ".join(parent.stripped_strings)[:300])
            parent = parent.parent
else:
    print("Слово 'ПИК' не найдено. Проверьте, что в debug.html загрузилась именно таблица.")
