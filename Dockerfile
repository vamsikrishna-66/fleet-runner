FROM node:22-alpine AS ui
WORKDIR /app
COPY package*.json ./
RUN npm ci
COPY index.html main.tsx tsconfig.json ./
RUN npm run build

FROM golang:1.24-alpine AS build
WORKDIR /app
COPY main.go go.mod ./
RUN CGO_ENABLED=0 go build -o /pool .

FROM python:3.12-slim
WORKDIR /app
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt
COPY *.py ./
COPY --from=build /pool .
COPY --from=ui /app/dist ./dist
USER 10001
CMD ["python","api.py"]
