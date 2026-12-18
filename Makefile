# InfiniteFarm - everyday commands. Windows: mingw32-make <target>. Machine values (COM port...) go in local.mk.
-include local.mk
PIO  ?= pio
ENV  ?= bed1
PORT ?=
PY   ?= python
UPLOAD := $(if $(PORT),--upload-port $(PORT),)
MONP   := $(if $(PORT),--port $(PORT),)

help: ## list targets
	@$(PY) -c "import re;[print('%-8s %s'%m.groups()) for m in re.finditer(r'^([a-z-]+):.*?## (.*)$$',open('Makefile').read(),re.M)]"

fw: ## build node firmware (ENV=bed1 or ENV=node)
	$(PIO) run -d firmware/node -e $(ENV)

flash: ## build + upload to the ESP32 (PORT=COM3 optional)
	$(PIO) run -d firmware/node -e $(ENV) -t upload $(UPLOAD)

mon: ## serial monitor 115200
	$(PIO) device monitor -b 115200 $(MONP)

secrets: ## create firmware/node/include/secrets.h (asks for Wi-Fi / MQTT passwords)
	$(PY) tools/fw_secrets.py

check: ## scan commits for secrets before git push
	$(PY) tools/secret_scan.py

.PHONY: help fw flash mon secrets check
