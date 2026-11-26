.PHONY: film validate keyframes shots music narration assemble smoke install

install:
	python -m pip install -r requirements.txt

validate:
	python -m pipeline.validate

smoke:
	python -m pipeline.smoke_test

keyframes:
	python -m pipeline.keyframes

shots:
	python -m pipeline.shots

music:
	python -m pipeline.music

narration:
	python -m pipeline.narration

assemble:
	python -m pipeline.assemble --aspect both

film:
	python -m pipeline.run_all
