import os

DATABASE_URL = os.environ['DATABASE_URL']
# 'local': a developer machine, where the first start creates LOCAL_USER_EMAIL. 'prod': nothing is created.
ENVIRONMENT = os.environ['ENVIRONMENT']
if ENVIRONMENT not in ('local', 'prod'):
    raise RuntimeError(f"ENVIRONMENT must be 'local' or 'prod', not {ENVIRONMENT!r}")
# The secret shared with the other services of the ecosystem: each side sends it and wants it from the other.
SERVICE_TOKEN = os.environ['SERVICE_TOKEN']
# Our session cookie: it carries the session token of the identity provider (HttpOnly, SameSite=Strict).
# Secure unless set to 'false', for http during development.
SESSION_COOKIE = 'celeno_session'
SESSION_COOKIE_SECURE = os.environ.get('SESSION_COOKIE_SECURE', 'true') != 'false'
SESSION_SECONDS = 8 * 60 * 60
# The front, where an invite link takes the patient; and how long the link lasts.
FRONT_URL = os.environ['FRONT_URL']  # the invite links point here
INVITE_DAYS = 7
# The accesses screen shows the last ones. ponytail: no pagination, add it when the doctor needs older ones.
ACCESSES_SHOWN = 200
# The admin's list of feedbacks. ponytail: no pagination, and the front's average covers only these; add a count and
# average query when there are more.
FEEDBACKS_SHOWN = 200
# /docs and /openapi.json tell how everything works inside: for development only.
SHOW_DOCS = os.environ.get('SHOW_DOCS', 'false') == 'true'
# Front origins allowed to call the API with the session cookie, comma separated.
CORS_ORIGINS = os.environ.get('CORS_ORIGINS', 'http://localhost:8099').split(',')
# Ory Kratos: the public API (login, sessions) and the admin one (identities), which listens on localhost only.
KRATOS_PUBLIC_URL = os.environ['KRATOS_PUBLIC_URL']
KRATOS_ADMIN_URL = os.environ['KRATOS_ADMIN_URL']
MIN_PASSWORD_LENGTH = 8  # Kratos' own default
# Where the unit is: what "today" means for a follow-up's date.
TIMEZONE = 'America/Sao_Paulo'
# The first access of a local install: the API creates this user when it starts, if its email is not registered.
LOCAL_USER_EMAIL = os.environ.get('LOCAL_USER_EMAIL')
LOCAL_USER_PWD = os.environ.get('LOCAL_USER_PWD')
