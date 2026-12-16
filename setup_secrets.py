from getpass import getpass

try:
    keyring = __import__("keyring")
except ImportError as exc:
    raise SystemExit("keyring is not installed. Run: pip install keyring") from exc

SERVICE = "HFRA_Phase2"


def set_secret(account: str, label: str) -> None:
    value = getpass(f"Enter {label}: ")
    if not value:
        raise ValueError(f"{label} cannot be empty")
    keyring.set_password(SERVICE, account, value)
    print(f"Saved {label} to Windows Credential Manager for service '{SERVICE}' and account '{account}'.")


def main() -> None:
    set_secret("hana_password", "HANA password")


if __name__ == "__main__":
    main()
