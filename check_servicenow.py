"""Check that the ServiceNow address and login in .env work:  python check_servicenow.py"""

import requests
from dotenv import load_dotenv

from config import Settings


def main() -> None:
    load_dotenv()
    settings = Settings.from_env()
    response = requests.get(
        f"{settings.servicenow_url}/api/now/table/incident",
        params={"sysparm_limit": 1},
        auth=(settings.servicenow_username, settings.servicenow_password),
        timeout=30,
    )
    if response.ok:
        print("ServiceNow accepted the login.")
    elif response.status_code == 401:
        print("ServiceNow refused the login (401). See step 3 in the README.")
    else:
        print(f"ServiceNow answered with status {response.status_code}.")


if __name__ == "__main__":
    main()
