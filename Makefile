.PHONY: run demo test serve clean

run:
	python3 -m agent_astral run "Size a replicated log index for a 40,000 events/s pipeline and propose a storage layout."

demo:
	python3 -m agent_astral demo

game:
	python3 -m agent_astral game --mock

test:
	python3 -m unittest discover -s tests -v

serve:
	python3 -m agent_astral serve --open

clean:
	find . -type d -name __pycache__ -prune -exec rm -rf {} +
	find . -name '*.pyc' -delete