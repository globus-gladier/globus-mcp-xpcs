.PHONY: help
help:
	@echo "Available targets:"
	@echo "  build        - Build the Podman container image"
	@echo "  run          - Run the Podman container (optional CONFIG_FILE, EXTRA_SERVICES, MCP_AUTH_TOKEN)"
	@echo "  sync         - Install dependencies"
	@echo "  format       - Format and fix code"
	@echo "  format-check - Check code formatting"
	@echo "  lint         - Run linter"
	@echo "  mypy         - Run type checker"
	@echo "  test         - Run tests"
	@echo "  coverage     - Run tests with coverage report (70% required)"
	@echo "  check        - Run all checks (format-check, lint, mypy, test)"

CONTAINER_IMAGE ?= globus-mcp-xpcs:local
GLOBUS_CLIENT_ID ?=
GLOBUS_CLIENT_SECRET ?=
MCP_AUTH_TOKEN ?=
CONFIG_FILE ?=
EXTRA_SERVICES ?=

ifneq ($(strip $(CONFIG_FILE)),)
CONFIG_VOLUME = --volume $(abspath $(CONFIG_FILE)):/root/.globus-mcp-xpcs.json:ro,z
endif

.PHONY: build
build:
	podman build --tag $(CONTAINER_IMAGE) .

.PHONY: run
run:
	podman run --rm --publish 8000:8000 \
		$(CONFIG_VOLUME) \
		--env GLOBUS_CLIENT_ID=$(GLOBUS_CLIENT_ID) \
		--env GLOBUS_CLIENT_SECRET=$(GLOBUS_CLIENT_SECRET) \
		--env MCP_AUTH_TOKEN=$(MCP_AUTH_TOKEN) \
		--env EXTRA_SERVICES="$(EXTRA_SERVICES)" \
		$(CONTAINER_IMAGE)

.PHONY: sync
sync:
	uv sync --all-extras --all-packages --group dev

.PHONY: format
format: 
	uv run ruff format
	uv run ruff check --fix

.PHONY: format-check
format-check:
	uv run ruff format --check

.PHONY: lint
lint: 
	uv run ruff check

.PHONY: mypy
mypy: 
	uv run mypy .

.PHONY: test
test: 
	uv run pytest 

.PHONY: coverage
coverage:
	uv run coverage run -m pytest
	uv run coverage report -m --fail-under=70

.PHONY: check
check: format-check lint mypy test

