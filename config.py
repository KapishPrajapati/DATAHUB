class Config:
    MYSQL_HOST="localhost"
    MYSQL_USER="root"
    MYSQL_PASSWORD="Mikasaisbest"
    MYSQL_DATABASE="datahub"

import os

class Config:

    SECRET_KEY=os.environ.get(
        "SECRET_KEY",
        "datahub-development-secret-key-change-this"
    )


    MYSQL_HOST='localhost'
    MYSQL_USER='root'
    MYSQL_PASSWORD='Mikasaisbest'
    MYSQL_DATABASE='datahub'