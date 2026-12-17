"""Short-lived connections. Owner predicates are mandatory even for opaque IDs."""

import hashlib
import os
import secrets
from uuid import uuid4

import psycopg
from argon2 import PasswordHasher
from argon2.exceptions import VerificationError
from psycopg.types.json import Jsonb
from starlette.exceptions import HTTPException

hasher = PasswordHasher(memory_cost=19456, time_cost=2, parallelism=1)
dummy = hasher.hash(secrets.token_hex())
COOKIE = "__Host-routeforge"


def db():
    return psycopg.connect(os.environ["DATABASE_URL"], connect_timeout=10, prepare_threshold=None)


def digest(token):
    return hashlib.sha256(token.encode()).hexdigest()


def authenticate(name, password, register):
    name = name.lower()
    with db() as c:
        if register:
            if not c.execute(
                "INSERT INTO accounts(name,hash) VALUES (%s,%s) ON CONFLICT DO NOTHING RETURNING name",
                (name, hasher.hash(password)),
            ).fetchone():
                raise HTTPException(409, "That username is unavailable.")
        else:
            row = c.execute("SELECT hash FROM accounts WHERE name=%s", (name,)).fetchone()
            try:
                hasher.verify(row[0] if row and row[0] != "google-only" else dummy, password)
            except VerificationError:
                raise HTTPException(401, "Check your username and password.") from None
            if not row:
                raise HTTPException(401, "Invalid credentials.")
        return issue(c, name)


def issue(c, name):
    token = secrets.token_urlsafe(32)
    c.execute("DELETE FROM sessions WHERE expires <= now()")
    c.execute("INSERT INTO sessions VALUES (%s,%s,now()+interval '7 days')", (digest(token), name))
    return token, name


def refresh_profile(owner, sub, details):
    with db() as c:
        if not c.execute(
            "UPDATE accounts SET display_name=COALESCE(%s,display_name),picture_url=%s WHERE name=%s AND google_sub=%s RETURNING name",
            (*details, owner, sub),
        ).fetchone():
            raise HTTPException(403, "Google account mismatch.")


def google_account(sub, details, owner=None, delete=False):
    with db() as c:
        if delete:
            if not c.execute(
                "DELETE FROM accounts WHERE name=%s AND google_sub=%s AND hash='google-only' RETURNING name",
                (owner, sub),
            ).fetchone():
                raise HTTPException(403, "Choose the Google account you signed up with.")
            return None
        if owner:
            try:
                c.execute(
                    "UPDATE accounts SET google_sub=%s,display_name=%s,picture_url=%s WHERE name=%s AND google_sub IS NULL",
                    (sub, *details, owner),
                )
            except psycopg.errors.UniqueViolation:
                raise HTTPException(
                    409, "This Google account already belongs to another workspace."
                ) from None
            return None
        # A Google subject, never a matching email or username, identifies an account.
        name = "user_" + secrets.token_hex(5)
        row = c.execute(
            "INSERT INTO accounts(name,hash,google_sub,display_name,picture_url) VALUES (%s,'google-only',%s,%s,%s) ON CONFLICT(google_sub) DO UPDATE SET display_name=COALESCE(excluded.display_name,accounts.display_name),picture_url=excluded.picture_url RETURNING name",
            (name, sub, *details),
        ).fetchone()
        return issue(c, row[0])


def identity(token, logout=False):
    if not token:
        return None
    with db() as c:
        if logout:
            c.execute("DELETE FROM sessions WHERE digest=%s", (digest(token),))
            return None
        row = c.execute(
            "SELECT owner FROM sessions WHERE digest=%s AND expires>now()", (digest(token),)
        ).fetchone()
        return row[0] if row else None


def listing(owner):
    with db() as c:
        chats = c.execute(
            "SELECT id::text,title,extract(epoch from updated)::bigint FROM chats WHERE owner=%s ORDER BY updated DESC LIMIT 100",
            (owner,),
        ).fetchall()
        notes = c.execute(
            "SELECT title FROM notes WHERE owner=%s ORDER BY title", (owner,)
        ).fetchall()
        linked, only, display, picture = c.execute(
            "SELECT google_sub IS NOT NULL,hash='google-only',display_name,picture_url FROM accounts WHERE name=%s",
            (owner,),
        ).fetchone()
        return {
            "displayName": display or ("Google account" if only else owner),
            "picture": picture,
            "googleLinked": linked,
            "googleOnly": only,
            "user": owner,
            "chats": chats,
            "notes": [n[0] for n in notes],
        }


def history(owner, key, delete=False):
    if not key:
        return []
    with db() as c:
        if delete:
            c.execute("DELETE FROM chats WHERE owner=%s AND id=%s", (owner, key))
            return []
        row = c.execute(
            "SELECT messages FROM chats WHERE owner=%s AND id=%s", (owner, key)
        ).fetchone()
        if not row:
            raise HTTPException(404, "Chat not found.")
        return row[0]


def save(owner, key, messages, turn):
    with db() as c:
        if key:
            row = c.execute(
                "UPDATE chats SET messages=%s,updated=now() WHERE owner=%s AND id=%s AND messages=%s RETURNING id",
                (Jsonb(messages + turn), owner, key, Jsonb(messages)),
            ).fetchone()
            if not row:
                raise HTTPException(409, "This conversation changed. Reopen it and retry.")
        else:
            key = uuid4()
            c.execute(
                "INSERT INTO chats(id,owner,title,messages) VALUES (%s,%s,%s,%s)",
                (key, owner, turn[0]["content"][:65], Jsonb(turn)),
            )
        return str(key)


def note(owner, title, body=None, remove=False):
    with db() as c:
        if remove:
            c.execute("DELETE FROM notes WHERE owner=%s AND title=%s", (owner, title))
        elif body is not None:
            if not c.execute(
                "INSERT INTO notes VALUES (%s,%s,%s) ON CONFLICT DO NOTHING RETURNING title",
                (owner, title, body),
            ).fetchone():
                raise HTTPException(409, "Choose a different note name.")
        else:
            row = c.execute(
                "SELECT body FROM notes WHERE owner=%s AND title=%s", (owner, title)
            ).fetchone()
            if not row:
                raise HTTPException(404, "Note not found.")
            return row[0]


def close_account(owner, password):
    with db() as c:
        row = c.execute("SELECT hash FROM accounts WHERE name=%s", (owner,)).fetchone()
        if row[0] == "google-only":
            raise HTTPException(403, "Verify your Google account.")
        try:
            hasher.verify(row[0], password)
        except VerificationError:
            raise HTTPException(403, "Incorrect password.") from None
        c.execute("DELETE FROM accounts WHERE name=%s", (owner,))


def rename(owner, key, title):
    with db() as c:
        if not c.execute(
            "UPDATE chats SET title=%s WHERE owner=%s AND id=%s RETURNING id", (title, owner, key)
        ).fetchone():
            raise HTTPException(404, "Chat not found.")


def check_link(owner, password):
    with db() as c:
        row = c.execute(
            "SELECT hash FROM accounts WHERE name=%s AND google_sub IS NULL FOR UPDATE",
            (owner,),
        ).fetchone()
        if not row:
            raise HTTPException(409, "A Google account is already linked.")
        try:
            hasher.verify(row[0], password)
        except VerificationError:
            raise HTTPException(403, "Incorrect password.") from None
