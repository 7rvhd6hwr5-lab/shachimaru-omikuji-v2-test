FROM python:3.12-slim
RUN apt-get update && apt-get install -y --no-install-recommends fonts-noto-cjk ca-certificates curl && rm -rf /var/lib/apt/lists/*
RUN mkdir -p /usr/local/share/fonts && curl -fL --retry 3 https://raw.githubusercontent.com/google/fonts/main/ofl/mochiypopone/MochiyPopOne-Regular.ttf -o /usr/local/share/fonts/MochiyPopOne-Regular.ttf
WORKDIR /app
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt
COPY *.py fortunes.json ./
COPY animations ./animations
COPY omikuji_art.png ./
COPY normal_*.gif ./
RUN python generate_animations.py
CMD ["python", "-u", "bot.py"]
