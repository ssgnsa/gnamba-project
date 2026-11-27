#!/bin/sh
set -e

echo "⏳ Application des migrations de la base de données..."
python -m app.core.migration_runner

echo "🚀 Démarrage de l'API..."
exec uvicorn app.main:app --host 0.0.0.0 --port 8000
