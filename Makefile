SHELL := /bin/bash

# Docker works too: make image ENGINE=docker
ENGINE ?= podman
IMAGE ?= claude-dev
DOMAINS ?= pypi.org files.pythonhosted.org
CLONE ?=
MOUNT ?=
ARGS ?=

# Expands a leading ~/, which the shell leaves alone in CLONE=~/repo.
path = $(patsubst ~/%,$(HOME)/%,$(1))

.DEFAULT_GOAL := help
.PHONY: help image claude list remove test

help: ## Show this help
	@grep -E '^[a-z]+:.*## ' $(MAKEFILE_LIST) | awk -F':.*## ' '{printf "  make %-8s %s\n", $$1, $$2}'

image: ## Build the image and load it into microsandbox
	set -o pipefail; $(ENGINE) build -t $(IMAGE) images/$(IMAGE) && \
	$(ENGINE) save $(IMAGE) | uv run msb load --tag $(IMAGE)

claude: ## Run Claude Code in the image (CLONE=repo or MOUNT=folder)
	uv run claude-sandbox --image $(IMAGE) $(addprefix --allow-domain ,$(DOMAINS)) \
	$(if $(CLONE),--clone "$(call path,$(CLONE))") $(if $(MOUNT),-w "$(call path,$(MOUNT))") $(ARGS)

list: ## List sandboxes
	uv run msb list

remove: ## Remove a sandbox, with its login and files (NAME=sandbox)
	@test -n "$(NAME)" || { echo "usage: make remove NAME=<sandbox>"; exit 1; }
	uv run msb remove $(NAME)

test: ## Check and test the OPA policies
	opa check --strict policy && opa test policy
