"""Shared cleanup for the disposable PostgreSQL containers in task 009."""
import subprocess


def remove_owned_container(run, name, password):
    """Return a safe failure description, or None after successful removal."""
    try:
        removal = run(['docker', 'rm', '-f', '-v', name], check=False)
    except (OSError, subprocess.SubprocessError) as error:
        detail = f'{type(error).__name__}: {error}'.replace(password, '<REDACTED>')
        return f'docker rm failed: {detail}'
    if removal.returncode != 0:
        return f'docker rm failed with exit {removal.returncode}'
    return None
