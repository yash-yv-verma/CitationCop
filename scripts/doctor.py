"""Local configuration check. Does not expose keys or contact remote services."""
import sys,importlib.metadata,json
from citationcop.config import Settings

def main():
    print('Python:',sys.version.split()[0])
    if sys.version_info<(3,11):raise SystemExit('Python 3.11+ is required')
    for name in ['fastapi','uvicorn','pydantic','httpx','python-multipart','pypdf','python-docx','reportlab']:
        try:print(name,importlib.metadata.version(name))
        except importlib.metadata.PackageNotFoundError:print(name,'MISSING: run python -m pip install -e .')
    print(json.dumps(Settings().public(),indent=2))
    print('No network requests were made. Provider credentials must be smoke-tested separately with a small paid pilot.')
if __name__=='__main__':main()
