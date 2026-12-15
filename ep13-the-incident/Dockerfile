# Stage 1: the kitchen. It has the tools to build things.
FROM python:3.12-alpine AS kitchen
RUN apk add --no-cache build-base linux-headers
RUN python -m venv /venv
COPY requirements.txt .
RUN /venv/bin/pip install --no-cache-dir -r requirements.txt

# Stage 2: the lunch box. Only what the app needs to run.
FROM python:3.12-alpine
COPY --from=kitchen /venv /venv
ENV PATH="/venv/bin:$PATH"
WORKDIR /app
COPY . .
USER nobody
EXPOSE 5000
CMD ["uwsgi", "--http", ":5000", "--module", "app:app", "--master", "--die-on-term"]
