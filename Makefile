.PHONY: capture validate check sync install-community check-community update-community test

capture:
	python3 scripts/skill_sync.py capture

validate:
	python3 scripts/skill_sync.py validate

check:
	python3 scripts/skill_sync.py check

sync:
	git pull --ff-only
	python3 scripts/skill_sync.py validate
	python3 scripts/skill_sync.py install
	python3 scripts/skill_sync.py check

install-community:
	python3 scripts/skill_sync.py install-community

check-community:
	python3 scripts/skill_sync.py check-community

update-community:
	npx skills update -g -y

test:
	python3 -m unittest discover -s tests -v
