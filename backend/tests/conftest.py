import os

# Debe ejecutarse antes de importar la app: los tests no necesitan BD real
os.environ.setdefault("DATABASE_URL", "postgresql+asyncpg://user:pass@localhost:5432/test")