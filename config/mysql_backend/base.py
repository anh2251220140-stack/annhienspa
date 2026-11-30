"""Allow a bounded wait for an available MySQL connection."""
from random import uniform
from time import monotonic, sleep

from django.db.backends.mysql.base import Database, DatabaseWrapper as MySQLDatabaseWrapper


def connection_limit_hit(error):
    code, *details = error.args
    return code in (1040, 1203) or (
        code == 1226 and details and "max_user_connections" in str(details[0]).lower()
    )


class DatabaseWrapper(MySQLDatabaseWrapper):
    def get_new_connection(self, conn_params):
        deadline = monotonic() + 1.25
        delay = 0.025
        while True:
            try:
                return super().get_new_connection(conn_params)
            except Database.Error as error:
                remaining = deadline - monotonic()
                if not error.args or not connection_limit_hit(error) or remaining <= 0:
                    raise
                sleep(min(remaining, delay * uniform(0.75, 1.25)))
                delay = min(0.15, delay * 2)
