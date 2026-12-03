COMPOSE = cd deploy && docker compose
COMPOSE_DEV = cd deploy && docker compose -f docker-compose.yml -f docker-compose.dev.yml --profile dev

PY ?= .venv/bin/python

.PHONY: env certs up dev down reset logs ps test test-integracion test-e2e lint front backup

env:            ## Crea deploy/.env a partir del ejemplo
	@test -f deploy/.env || cp deploy/.env.example deploy/.env

certs:          ## Genera el certificado TLS autofirmado para Nginx
	@mkdir -p deploy/nginx/certs
	openssl req -x509 -nodes -newkey rsa:2048 -days 365 \
	  -subj "/CN=localhost" \
	  -keyout deploy/nginx/certs/simulif.key -out deploy/nginx/certs/simulif.crt

up: env         ## Construye y levanta todo (producción simulada)
	$(COMPOSE) up -d --build

dev: env        ## Levanta todo con MailHog y puertos de BD publicados
	$(COMPOSE_DEV) up -d --build

down:
	$(COMPOSE) down

reset:          ## Borra contenedores y DATOS (vuelve a correr los scripts de init)
	$(COMPOSE) --profile dev down -v

logs:
	$(COMPOSE) logs -f api scheduler

ps:
	$(COMPOSE) ps

test:           ## Pruebas del backend con cobertura
	cd backend && $(PY) -m pytest


test-integracion:  ## Flujo completo contra las BD reales (requiere `make dev`)
	set -a && . deploy/.env && set +a && cd backend && \
	DATABASE_URL="postgresql+psycopg://$$POSTGRES_USER:$$POSTGRES_PASSWORD@localhost:5432/$$POSTGRES_DB" \
	MONGO_URL="mongodb://$$MONGO_USER:$$MONGO_PASSWORD@localhost:27017/?authSource=admin" \
	MINIO_ENDPOINT=localhost:9000 NOTIFICACIONES_SMTP_HABILITADO=false SMTP_HOST= \
	$(PY) -m pytest tests/integration -v -p no:cacheprovider --cov=app --cov-report=term-missing:skip-covered

test-e2e:       ## Flujo completo contra el sistema desplegado (requiere `make up`)
	cd backend && SIMULIF_E2E_URL=https://localhost $(PY) -m pytest tests/integration -v -p no:cacheprovider --no-cov -W ignore::urllib3.exceptions.InsecureRequestWarning

lint:
	cd backend && ruff check app tests && mypy app

front:          ## Servidor de desarrollo del frontend (proxy a localhost:8000)
	cd frontend && npm run dev

backup:
	./deploy/scripts/backup.sh
