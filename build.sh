#!/usr/bin/env bash
set -o errexit

pip install -r requirements.txt
python manage.py collectstatic --no-input

# On a paid Render plan, move this command to preDeployCommand and remove it here.
python manage.py migrate --no-input
