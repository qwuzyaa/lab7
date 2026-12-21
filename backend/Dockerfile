FROM python:3.12
WORKDIR /app
COPY pyproject.toml pdm.lock ./
RUN pip install pdm
COPY . .
RUN pdm install --prod
ENTRYPOINT ["pdm", "run", "python", "-m", "user_backend"]
