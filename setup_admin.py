"""One-time local owner setup; does not expose a public admin signup form."""
import argparse
from getpass import getpass
import advanced

def main():
    parser=argparse.ArgumentParser(description="Set the private local StudyMate admin password.")
    parser.add_argument("--reset",action="store_true",help="Replace the existing local owner password (owner computer only).")
    args=parser.parse_args()
    if advanced.owner_configured() and not args.reset:
        print("Owner password already configured. Open Admin Workspace and sign in. If forgotten, run python setup_admin.py --reset on your own computer.")
        return
    if args.reset and input("Replace local owner password? Type RESET to continue: ").strip()!="RESET":
        print("Cancelled.");return
    password=getpass("Create a private admin password (16-128 characters): ")
    confirm=getpass("Confirm private admin password: ")
    if password!=confirm:
        print("Passwords did not match. Run this command again.");return
    try:
        advanced.set_owner_password(password,reset=args.reset)
    except (ValueError,OSError) as e:
        print(f"Setup not completed: {e}");return
    print("Admin password saved securely in the local database. Open Admin Workspace and enter the password. Do not publish the database or password.")
if __name__=="__main__":main()
