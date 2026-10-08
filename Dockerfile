FROM python:3.12-slim
WORKDIR /app
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt
COPY tradingcity ./tradingcity
COPY dashboard ./dashboard
COPY config ./config
ENV PYTHONUNBUFFERED=1 TZ=America/New_York
CMD ["python", "-m", "tradingcity.live"]
