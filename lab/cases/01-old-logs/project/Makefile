.PHONY: run test deploy

run:
	flask --app app.main run --port 8000 --debug

test:
	python -m unittest discover tests

deploy:
	./deploy/deploy.sh
