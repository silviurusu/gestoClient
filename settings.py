import os

BASE_DIR = os.path.normpath(os.path.dirname(os.path.realpath(__file__)))

SECRET_KEY = ""

EMAIL_PORT = 587
EMAIL_USE_TLS = True
DEFAULT_FROM_EMAIL = ""

EMAIL_HOST = ""
EMAIL_HOST_USER = ""
EMAIL_HOST_PASSWORD = ""

DOC_IMP_SERVER_RUNNING="DocImpServer ruleaza, nu fa nimic"
TASK_FINISHED="Taskul s-a terminat cu succes"
# ultimul rand de substanta dintr-o rulare care n-a gasit nimic de exportat; dupa el
# curata delete_empty_trace_files jurnalul rularii
NOTHING_TO_EXPORT="Nu sunt operatii marcate pentru export in WinMentor"
# la fel, pentru rapoartele de exportat; o rulare le scrie pe cele ale cererilor pe care le-a facut
NO_REPORTS_TO_EXPORT="Nu sunt rapoarte de exportat in WinMentor"
# inceputul randului cu care o rulare se retrage fiindca DocImpServer face un import in curs, sub
# pragul rularii; nu contine DOC_IMP_SERVER_RUNNING, marcajul alarmei pe care watchdog-ul o ocoleste
DOC_IMP_SERVER_BUSY="DocImpServer ruleaza de "
# ultima linie de substanta a unei rulari main.py care exporta din Gesto, inainte de inchidere:
# GOL cand nu a preluat nicio operatie si niciun raport, NU E GOL cand a preluat cel putin unul
RUN_RESULT_EMPTY="Rezultat rulare: GOL - nicio operatie si niciun raport de exportat"
RUN_RESULT_NOT_EMPTY="Rezultat rulare: NU E GOL - au fost operatii sau rapoarte de exportat"
MAINTENANCE_LOG_DETAILS="maintenance"

# codurile cu care iese main.py; scheduler.log le noteaza ca "cod N", ca o rulare
# oprita de garda sau de o exceptie sa nu mai arate la fel cu una reusita
EXIT_OK = 0
EXIT_ERROR = 1
EXIT_DOC_IMP_SERVER_RUNNING = 2

TEMPLATES = [
    {
        'BACKEND': 'django.template.backends.django.DjangoTemplates',
        'DIRS': [
            os.path.join(BASE_DIR, "templates"),
        ],
        'APP_DIRS': True,
        'OPTIONS': {
            'context_processors': [
                'django.template.context_processors.debug',
                'django.template.context_processors.request',
                'django.contrib.auth.context_processors.auth',
                'django.contrib.messages.context_processors.messages',
            ],
            'debug':True,
        },
    },
]

try:
    from local_settings import *
except ImportError:
    pass