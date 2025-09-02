from celery import Celery
import os
from dotenv import load_dotenv

# Load environment variables from .env
load_dotenv()
print("Broker:", os.environ.get("CELERY_BROKER_URL"))
print("Backend:", os.environ.get("CELERY_RESULT_BACKEND"))

# Create Celery app using Redis as broker and result backend
app = Celery(
    'celery_test',
    broker=os.environ.get("CELERY_BROKER_URL"),
    backend=os.environ.get("CELERY_RESULT_BACKEND")
)

# Sample task
@app.task
def add(x, y):
    return x + y




