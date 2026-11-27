import os
os.environ["SECRET_KEY"] = "test-only-secret"
os.environ["DATABASE_URL"] = "sqlite:///test.db"
os.environ["APP_ENV"] = "development"
