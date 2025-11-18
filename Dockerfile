FROM python:3.11-slim

# Set working directory
WORKDIR /app

# Install dependencies
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

# Copy application code
COPY src/ ./src/

# Create backup directory
RUN mkdir -p /backups

# Set environment variables
ENV PYTHONUNBUFFERED=1
ENV BACKUP_PATH=/backups

# Health check
HEALTHCHECK --interval=1h --timeout=10s --start-period=10s --retries=3 \
    CMD python -c "import os; import sys; sys.exit(0 if os.path.exists('/backups') else 1)"

# Run the application
CMD ["python", "-m", "src.main"]
