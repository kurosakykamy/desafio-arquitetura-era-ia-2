.PHONY: eval gate baseline unit
eval:
	python3 -m evals.runner.run --out evals/reports/report.json
gate:
	python3 -m evals.runner.gate --baseline evals/baselines/v1-baseline.json
baseline:
	python3 -m evals.runner.run --out evals/baselines/v1-baseline.json
unit:
	pytest -q
