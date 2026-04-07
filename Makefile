.PHONY: run install clean

# Default command: install dependencies and run the app
all: install run

# Run the FastAPI application with reload enabled
run:
	@echo "Starting RAG System..."
	@./venv/bin/python -m uvicorn app.main:app --host 0.0.0.0 --port 8000 --reload

# Install or update dependencies
install:
	@echo "Installing dependencies..."
	@./venv/bin/pip install -r requirements.txt

# Remove temporary files and cache
clean:
	@echo "Cleaning up..."
	@find . -type d -name "__pycache__" -exec rm -rf {} +
	@find . -type f -name "*.pyc" -delete
