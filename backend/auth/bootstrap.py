import getpass
import sys
import warnings

from pydantic import ValidationError

from auth.schemas import BootstrapCredentials
from auth.security import hash_password
from auth.store import AuthStore, BootstrapConflict


def main() -> int:
    if not sys.stdin.isatty():
        print("Run this command interactively in PowerShell.", file=sys.stderr)
        return 1
    try:
        email = input("Initial admin email: ")
        with warnings.catch_warnings():
            warnings.simplefilter("error", getpass.GetPassWarning)
            password = getpass.getpass("Initial admin password: ")
            confirmation = getpass.getpass("Repeat password: ")
    except (EOFError, KeyboardInterrupt, getpass.GetPassWarning):
        print("\nAdmin setup canceled.", file=sys.stderr)
        return 1
    if password != confirmation:
        print("Passwords differ.", file=sys.stderr)
        return 1

    try:
        body = BootstrapCredentials(email=email, password=password)
    except ValidationError:
        print("Enter a valid email and a password of 15–128 characters.", file=sys.stderr)
        return 1

    store = AuthStore()
    store.initialize()
    try:
        store.create(body.email, hash_password(body.password.get_secret_value()), bootstrap=True)
    except BootstrapConflict:
        print("An admin or an account with that email already exists.", file=sys.stderr)
        return 1

    print("Initial administrator created.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
