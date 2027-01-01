FROM python:3.12-slim
RUN apt-get update && apt-get install -y --no-install-recommends fonts-noto-cjk ca-certificates curl && rm -rf /var/lib/apt/lists/*
RUN mkdir -p /usr/local/share/fonts && curl -fL --retry 3 https://raw.githubusercontent.com/google/fonts/main/ofl/mochiypopone/MochiyPopOne-Regular.ttf -o /usr/local/share/fonts/MochiyPopOne-Regular.ttf
WORKDIR /app
COPY *.py requirements.txt fortunes.json naro_content.json omikuji_art.png normal_*.gif /app/
RUN pip install --no-cache-dir -r requirements.txt
RUN python generate_animations.py
COPY animations/naro_normal.gif /app/animations/naro_normal.gif
CMD ["python", "-u", "upgrade_preflight.py"]
