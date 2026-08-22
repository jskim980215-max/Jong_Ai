FROM python:3.11-slim
WORKDIR /app
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt
COPY . .
RUN chmod +x start.sh
# Render 등이 주입하는 $PORT 로 바인딩 (없으면 8000). 시작 시 마이그레이션+시드 후 기동.
CMD ["sh", "start.sh"]
