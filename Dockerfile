FROM python:3.11-alpine

WORKDIR /myapp

COPY requirements.txt .

RUN pip install --no-cache-dir -r requirements.txt

# Copy your project files
COPY . .

# Run your app (change this if needed)
CMD ["python", "app.py"]


