FROM python:3.12-slim
WORKDIR /app
COPY requirements.txt .
RUN --mount=type=secret,id=ca if [ -f /run/secrets/ca ]; then export PIP_CERT=/run/secrets/ca; fi; pip install --no-cache-dir -r requirements.txt && useradd -m echo && mkdir instance && chown echo instance
COPY --chown=echo:echo . .
USER echo
CMD ["python","-c","from app import app; app.run(host='0.0.0.0',port=5050)"]
