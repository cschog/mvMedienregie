# MV Medienregie

Native GTK 3 / Python application for Linux Mint (Cinnamon).

## Development
- Run tests: `/usr/bin/python3 -m unittest discover -s tests -v`.
- Build Debian package: `./build-deb.sh`.
- Keep the package and Python module versions synchronized.
- Test hardware integrations on the actual target systems before a live event.

## Safety and compatibility
- Preserve the existing profile format and persistent recovery journal.
- Persist and verify the original system state before modifying it. Failed restoration must remain retryable.
- Never store account tokens, personal configuration files, recovery journals, or credentials in the repository.
- Don't start OneDrive, install packages, connect/disconnect hardware, or alter user settings implicitly during diagnostics.
- The GUI runs as a normal desktop user. Administrative actions require explicit confirmation.
- Keep OBS out until explicitly requested again.
