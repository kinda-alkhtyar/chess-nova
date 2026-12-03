"""Build a Phase 01 source archive without runtime data."""
from pathlib import Path
from zipfile import ZipFile, ZIP_DEFLATED

root = Path(__file__).resolve().parents[1]
output = root / 'Chess_Arena_Phase01.zip'
directories = ['app', 'migrations', 'tests', 'scripts', 'docs', '.github']
files = ['.gitattributes', 'PROJECT_STATUS.md', 'promt.txt', 'AGENTS.md', 'requirements.txt', 'requirements-dev.txt', '.env.example', '.gitignore', 'pytest.ini', 'run.py', 'wsgi.py', 'setup.bat', 'run.bat', 'README.md', 'README_AR.md', 'CHANGELOG.md', 'THIRD_PARTY_LICENSES.md']
paths = [root / file for file in files]
for directory in directories:
    paths.extend(path for path in (root / directory).rglob('*') if path.is_file() and '__pycache__' not in path.parts)
with ZipFile(output, 'w', compression=ZIP_DEFLATED) as archive:
    for path in sorted(paths):
        archive.write(path, 'Chess-Arena/' + path.relative_to(root).as_posix())
print(f'{output.name}: {len(paths)} files')
