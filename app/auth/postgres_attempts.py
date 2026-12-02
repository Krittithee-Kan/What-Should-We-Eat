"""Login throttling shared across hosted instances."""
from app.auth.accounts import TooManyAttemptsError
from app.data.cloud_postgres import query


class PostgresAttempts:
    def check(self, username):
        locked = query("""SELECT locked_until > now() FROM public.login_attempts
                          WHERE username=%s""", (username,))
        if locked:
            raise TooManyAttemptsError("Too many wrong attempts. Please wait a minute and try again.")

    def fail(self, username, max_attempts, lock_seconds):
        query("""INSERT INTO public.login_attempts AS a (username, failures, locked_until)
                 VALUES (%(username)s, 1,
                   CASE WHEN %(maximum)s <= 1 THEN now() + %(seconds)s * interval '1 second' END)
                 ON CONFLICT(username) DO UPDATE SET
                   failures = CASE WHEN a.locked_until <= now() THEN 1 ELSE a.failures + 1 END,
                   locked_until = CASE
                     WHEN a.locked_until > now() THEN a.locked_until
                     WHEN (CASE WHEN a.locked_until <= now() THEN 1 ELSE a.failures + 1 END) >= %(maximum)s
                       THEN now() + %(seconds)s * interval '1 second'
                     ELSE NULL END""",
              {"username": username, "maximum": max_attempts, "seconds": lock_seconds})

    def clear(self, username):
        query("DELETE FROM public.login_attempts WHERE username=%s", (username,))
