
.PHONY: install test run pipeline rebuild clean

install:
	pip install -r requirements.txt

test:
	python -m pytest tests/ -v

run:
	streamlit run dashboard/app.py

# Incremental run: downloads and loads only what is new (NFR-01, AC-1.1).
pipeline:
	python -m pipeline.run_pipeline

# Clean-machine rebuild: deletes the warehouse and rebuilds from raw data.
rebuild:
	python -m pipeline.run_pipeline --fresh

clean:
	find . -type d -name "__pycache__" -exec rm -r {} +
