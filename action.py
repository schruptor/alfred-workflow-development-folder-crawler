#!/usr/bin/env python3
import json
import os
import shutil
import subprocess
import sys
import time
from pathlib import Path

WORKFLOW_DIR = Path(__file__).resolve().parent
CACHE_FILE = WORKFLOW_DIR / 'project_cache.json'
RECENTS_FILE = WORKFLOW_DIR / 'recent_projects.json'
SETTINGS_FILE = WORKFLOW_DIR / 'settings.json'

FALLBACK_PATH = '/opt/homebrew/bin:/usr/local/bin:/usr/bin:/bin:/usr/sbin:/sbin'


def run_shell(command: str):
    env = os.environ.copy()
    env['PATH'] = env.get('PATH', '') + (':' if env.get('PATH') else '') + FALLBACK_PATH
    completed = subprocess.run(['/bin/zsh', '-lc', command], env=env, capture_output=True, text=True)
    return completed


def notify(title: str, text: str):
    esc_title = title.replace('"', '\\"')
    esc_text = text.replace('"', '\\"')
    subprocess.run(['/usr/bin/osascript', '-e', f'display notification "{esc_text}" with title "{esc_title}"'], check=False)


def save_recent(path: str):
    try:
        recents = {}
        if RECENTS_FILE.exists():
            recents = json.loads(RECENTS_FILE.read_text(encoding='utf-8'))
        recents[path] = int(time.time())
        RECENTS_FILE.write_text(json.dumps(recents, indent=2, ensure_ascii=False) + '\n', encoding='utf-8')
    except Exception:
        pass


def clear_cache_and_rebuild():
    if CACHE_FILE.exists():
        CACHE_FILE.unlink()
    notify('Development Folder Crawler', 'Index wurde neu aufgebaut beim nächsten Aufruf.')


def main():
    action = os.getenv('action', 'default')
    command = os.getenv('command', '')
    project_path = os.getenv('project_path', '')

    if action == 'open_settings':
        result = run_shell(f"open {shlex_quote(project_path)}")
        if result.returncode != 0:
            notify('Development Folder Crawler', 'settings.json konnte nicht geöffnet werden.')
        return

    if action == 'reindex':
        clear_cache_and_rebuild()
        return

    if command:
        result = run_shell(command)
        if result.returncode == 0:
            if project_path:
                save_recent(project_path)
            return

        if 'phpstorm' in command.lower() and 'not found' in (result.stderr or '').lower():
            fallback = run_shell(f"open -na 'PhpStorm.app' --args {shlex_quote(project_path)}")
            if fallback.returncode == 0:
                save_recent(project_path)
                notify('Development Folder Crawler', 'PhpStorm Launcher fehlte. App wurde direkt geöffnet.')
                return
            notify('Development Folder Crawler', 'PhpStorm konnte nicht geöffnet werden. Installiere den Launcher via Tools > Create Command-line Launcher.')
            return

        message = (result.stderr or result.stdout or 'Befehl fehlgeschlagen').strip().splitlines()[0][:180]
        notify('Development Folder Crawler', message)
        return

    arg_path = sys.argv[1] if len(sys.argv) > 1 else ''
    if arg_path:
        result = run_shell(f"open {shlex_quote(arg_path)}")
        if result.returncode == 0:
            save_recent(arg_path)


def shlex_quote(s: str) -> str:
    return subprocess.list2cmdline([s]) if s else "''"


if __name__ == '__main__':
    main()
