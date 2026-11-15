.PHONY: catalog capture validate verify install check sync install-community check-community update-community new-skills sync-new-skills test
.DEFAULT_GOAL := catalog

new-skills:
	python3 scripts/skill_sync.py new-skills

sync-new-skills:
	python3 scripts/skill_sync.py sync-new-skills

catalog:
	python3 scripts/skill_sync.py catalog

capture:
	python3 scripts/skill_sync.py capture

validate:
	python3 scripts/skill_sync.py validate

verify: validate test

install:
	python3 scripts/skill_sync.py install

check:
	python3 scripts/skill_sync.py check

sync:
	git pull --ff-only
	python3 scripts/skill_sync.py validate
	python3 scripts/skill_sync.py install
	python3 scripts/skill_sync.py check

install-community:
	python3 scripts/skill_sync.py install

check-community:
	python3 scripts/skill_sync.py check-community

update-community:
	python3 scripts/skill_sync.py update-community

test:
	python3 -m unittest discover -s tests -v
