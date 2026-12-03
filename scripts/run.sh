#!/bin/sh

set -e

whoami

#python manage.py wait_for_db
python manage.py makemigrations mainapp  --noinput #|| true --noinput
python manage.py migrate mainapp --no-input
python manage.py collectstatic --noinput
gunicorn --bind 0.0.0.0:8004 core.wsgi:application --workers 3
#python manage.py runserver 0.0.0.0:8004

