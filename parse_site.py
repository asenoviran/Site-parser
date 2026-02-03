import requests
import re
import warnings
from bs4 import BeautifulSoup, XMLParsedAsHTMLWarning
from urllib.parse import urljoin, urlparse
from collections import deque

# отключаем warning про XML
# Иногда сайты возвращают XML, но мы парсим его как HTML.
# Чтобы не засорять вывод предупреждениями, их фильтруем.
warnings.filterwarnings("ignore", category=XMLParsedAsHTMLWarning)

#  регулярки
# Регулярка для поиска email в тексте
EMAIL_REGEX = re.compile(r"[a-zA-Z0-9_.+-]+@[a-zA-Z0-9-]+\.[a-zA-Z0-9-.]+")
# Регулярка для поиска телефонов (разные форматы: +7, +996, с пробелами, скобками)
PHONE_REGEX = re.compile(r"\+?\d[\d\s\-\(\)]{7,}\d")


#  Функция: получить HTML страницы
def get_page_content(url: str) -> str:
    """
    Делаю GET-запрос к странице по URL.
    Если не удалось загрузить страницу (сетевая ошибка, 404 и т.д.) — возвращаю пустую строку.
    """
    try:
        resp = requests.get(url, timeout=10)
        resp.raise_for_status()  # проверка на ошибки HTTP
        return resp.text
    except requests.RequestException:
        return ""


#  Функция: извлечь email
def extract_emails(text: str) -> set[str]:
    """
    На вход текст HTML.
    Возвращает множество уникальных email-адресов.
    """
    return set(re.findall(EMAIL_REGEX, text))


#  Функция: извлечь телефоны
def extract_phones(text: str) -> set[str]:
    """
    На вход текст HTML.
    Возвращает множество уникальных телефонных номеров.
    Фильтрует:
    - короткие/слишком длинные цифры
    - даты формата 2024-10-07
    - строки без признаков телефона (+, (), -)
    """
    phones = set()

    for raw in re.findall(PHONE_REGEX, text):
        cleaned = re.sub(r"\s+", " ", raw.strip())  # убираем лишние пробелы
        digits = re.sub(r"\D", "", cleaned)  # оставляем только цифры

        # длина телефона должна быть 10-15 цифр
        if not (10 <= len(digits) <= 15):
            continue

        # отсекаем даты (например 2024-10-07)
        if re.match(r"^(19|20)\d{2}[-\s]", cleaned):
            continue

        # должен быть явно телефонный символ
        if not any(x in cleaned for x in ["+", "(", ")"]):
            continue

        phones.add(cleaned)

    return phones


#  Функция: основной обход сайта
def parse_site(start_url: str, max_pages: int = 30) -> dict:
    """
    Обходит сайт одного домена.
    Собирает email и телефоны с нескольких страниц.

    Параметры:
    - start_url: стартовый URL сайта
    - max_pages: ограничение количества страниц, чтобы не зациклиться

    Возвращает словарь:
    {
        "url": start_url,
        "emails": [...],
        "phones": [...]
    }
    """
    domain = urlparse(start_url).netloc  # определяем домен сайта

    visited = set()  # уже посещенные страницы
    queue = deque([start_url])  # страницы в очереди на обход

    emails = set()
    phones = set()

    while queue and len(visited) < max_pages:
        url = queue.popleft()
        if url in visited:
            continue

        visited.add(url)

        html = get_page_content(url)
        if not html:
            continue

        # Превращаем HTML в текст, чтобы проще искать email/телефоны
        soup = BeautifulSoup(html, "html.parser")
        text = soup.get_text(separator=" ")

        # Собираем email и телефоны
        emails.update(extract_emails(text))
        phones.update(extract_phones(text))

        # Ищем ссылки на другие страницы сайта
        for a in soup.find_all("a", href=True):
            next_url = urljoin(url, a["href"])
            parsed = urlparse(next_url)

            # Добавляем только ссылки на этот же домен и которые еще не посещали
            if parsed.netloc == domain and next_url not in visited:
                queue.append(next_url)

    return {
        "url": start_url,
        "emails": sorted(emails),
        "phones": sorted(phones)
    }


#  Основной цикл
if __name__ == "__main__":
    # Пример для mbank.kg
    result = parse_site('https://mbank.kg')
    print(f"URL: {result['url']}")
    print("-" * 50)
    print(f"Emails: {', '.join(result['emails'])}")
    print(f"Phones: {', '.join(result['phones'])}")
    print("-" * 50)

# https://mbank.kg
# https://www.mozilla.org
# https://www.djangoproject.com
# https://stripe.com
# https://www.python.org

