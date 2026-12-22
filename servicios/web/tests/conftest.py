import os

import django

os.environ["DJANGO_SETTINGS_MODULE"] = "configuracion.settings"
django.setup()
