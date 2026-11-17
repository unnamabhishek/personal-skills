.PHONY: catalog capture validate verify install check sync install-community check-community update-community new-skills sync-new-skills test audit cleanup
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
	./skillsctl install-from-repo --use-checkout

check:
	./skillsctl check-local

sync:
	./skillsctl install-from-repo

install-community: install

check-community:
	python3 scripts/skill_sync.py check-community

update-community:
	./skillsctl pull-upstream

audit:
	./skillsctl audit-catalog

cleanup:
	./skillsctl cleanup

test:
	python3 -m unittest discover -s tests -v
