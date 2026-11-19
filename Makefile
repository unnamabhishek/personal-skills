.PHONY: catalog validate verify test audit cleanup
.DEFAULT_GOAL := catalog

catalog:
	python3 -m scripts.skill_sync catalog

validate:
	python3 -m scripts.skill_sync validate

verify: validate test

test:
	python3 -m unittest discover -s tests -v

audit:
	./skillsctl audit-catalog

cleanup:
	./skillsctl cleanup
