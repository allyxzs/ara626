.PHONY: test demo grafico serve assets check clean

test:
	python3 -m unittest discover -s tests -v

demo:
	./bin/ara626 demo

grafico:
	./bin/ara626 grafico assets/grafico.svg

serve:
	./bin/ara626 serve

assets:
	python3 tools/make_assets.py

check: test
	./bin/ara626 demo
	./bin/ara626 grafico /tmp/grafico-626.svg
	diff assets/grafico.svg /tmp/grafico-626.svg

clean:
	find . -name __pycache__ -type d -exec rm -rf {} +
