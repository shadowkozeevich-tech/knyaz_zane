# Используем стабильную версию Python
FROM python:3.11-slim

# Устанавливаем системные зависимости для работы с видео и изображениями
RUN apt-get update && apt-get install -y \
    ffmpeg \
    libmagic1 \
    && rm -rf /var/lib/apt/lists/*

# Создаем рабочую директорию
WORKDIR /app

# Копируем список зависимостей
COPY requirements.txt .

# Устанавливаем библиотеки Python
RUN pip install --no-cache-dir -r requirements.txt

# Копируем весь код бота в контейнер
COPY . .

# Создаем файл базы данных (если нужно заранее) или просто даем права
RUN touch bot.db

# Команда для запуска бота (замени main.py на имя своего файла)
CMD ["python", "main.py"]
