#!/bin/sh
set -e

host="${MYSQL_HOST:-db}"
port="${MYSQL_PORT:-3306}"

echo "Waiting for MySQL at ${host}:${port}..."
until python -c "import socket; socket.create_connection(('${host}', ${port}), timeout=2)" 2>/dev/null; do
    sleep 1
done
echo "MySQL is up."

python manage.py migrate --noinput
python manage.py collectstatic --noinput

exec "$@"
