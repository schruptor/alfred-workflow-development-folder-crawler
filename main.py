#!/usr/bin/env python3
import json
import os
import sys
import time
from pathlib import Path

WORKFLOW_DIR = Path(__file__).resolve().parent
SETTINGS_FILE = WORKFLOW_DIR / 'settings.json'
CACHE_FILE = WORKFLOW_DIR / 'project_cache.json'
RECENTS_FILE = WORKFLOW_DIR / 'recent_projects.json'
CACHE_TTL = 20

DEFAULT_SETTINGS = {
    "editor_command": "open -a 'Visual Studio Code' '{path}'",
    "roots": [
        {
            "name": "Example Workspace",
            "path": str(Path.home() / 'Developer'),
            "emoji": "💻"
        }
    ],
    "modifier_actions": {
        "alt": {
            "label": "Terminal",
            "subtitle": "Open project in Terminal.app",
            "command": "open -a Terminal '{path}'"
        },
        "ctrl": {
            "label": "Copy Path",
            "subtitle": "Copy absolute path to clipboard",
            "command": "printf %s {path_q} | pbcopy"
        },
        "shift": {
            "label": "Reveal",
            "subtitle": "Reveal project in Finder",
            "command": "open -R '{path}'"
        },
        "cmd": {
            "label": "iTerm",
            "subtitle": "Open project in iTerm (customize if needed)",
            "command": "open -a iTerm '{path}'"
        }
    }
}

MOD_KEYS = ["alt", "ctrl", "shift", "cmd"]


def load_json(path: Path, default):
    try:
        return json.loads(path.read_text(encoding='utf-8'))
    except Exception:
        return default


def save_json(path: Path, data):
    path.write_text(json.dumps(data, indent=2, ensure_ascii=False) + "\n", encoding='utf-8')


def load_settings():
    if not SETTINGS_FILE.exists():
        save_json(SETTINGS_FILE, DEFAULT_SETTINGS)
        return DEFAULT_SETTINGS
    settings = load_json(SETTINGS_FILE, DEFAULT_SETTINGS)
    if not isinstance(settings, dict):
        return DEFAULT_SETTINGS
    return settings


def shell_quote_single(value: str) -> str:
    return value.replace("'", "'\\''")


def normalize_command(template: str, path: str, root_name: str, project_name: str) -> str:
    import shlex
    return template.format(
        path=shell_quote_single(path),
        path_q=shlex.quote(path),
        root_name=shell_quote_single(root_name),
        root_name_q=shlex.quote(root_name),
        project_name=shell_quote_single(project_name),
        project_name_q=shlex.quote(project_name),
    )


def root_signature(settings):
    sig = []
    for root in settings.get('roots', []):
        path = Path(os.path.expanduser(str(root.get('path', '')).strip())).resolve()
        try:
            stat = path.stat()
            sig.append([str(path), int(stat.st_mtime)])
        except Exception:
            sig.append([str(path), 0])
    return sig


def scan_projects(settings):
    projects = []
    for root in settings.get('roots', []):
        root_name = str(root.get('name', '')).strip() or 'Workspace'
        root_path = Path(os.path.expanduser(str(root.get('path', '')).strip())).resolve()
        emoji = str(root.get('emoji', '📁')).strip() or '📁'
        if not root_path.exists() or not root_path.is_dir():
            continue
        try:
            for child in sorted(root_path.iterdir(), key=lambda p: p.name.lower()):
                if child.is_dir() and not child.name.startswith('.'):
                    projects.append({
                        'uid': f'{root_name}:{child}',
                        'title': f'{emoji} {child.name}',
                        'subtitle': f'{root_name} • {child}',
                        'match': f"{child.name} {root_name} {child}",
                        'arg': str(child),
                        'project_name': child.name,
                        'root_name': root_name,
                        'emoji': emoji,
                    })
        except PermissionError:
            continue
    return projects


def load_cache(settings):
    sig = root_signature(settings)
    settings_mtime = int(SETTINGS_FILE.stat().st_mtime) if SETTINGS_FILE.exists() else 0
    now = time.time()
    cached = load_json(CACHE_FILE, {})
    if (
        isinstance(cached, dict)
        and cached.get('settings_mtime') == settings_mtime
        and cached.get('root_signature') == sig
        and now - float(cached.get('created_at', 0)) < CACHE_TTL
    ):
        return cached.get('projects', [])
    projects = scan_projects(settings)
    save_json(CACHE_FILE, {
        'created_at': now,
        'settings_mtime': settings_mtime,
        'root_signature': sig,
        'projects': projects,
    })
    return projects


def load_recents():
    rec = load_json(RECENTS_FILE, {})
    if not isinstance(rec, dict):
        return {}
    return {str(k): int(v) for k, v in rec.items()}


def subsequence_score(query: str, text: str) -> float:
    if not query:
        return 0.0
    q = query.lower()
    t = text.lower()
    pos = -1
    span_start = None
    for ch in q:
        pos = t.find(ch, pos + 1)
        if pos == -1:
            return -1.0
        if span_start is None:
            span_start = pos
    span = pos - (span_start or 0) + 1
    density_bonus = len(q) / max(span, 1)
    prefix_bonus = 0.8 if t.startswith(q) else 0.0
    contains_bonus = 0.6 if q in t else 0.0
    return density_bonus + prefix_bonus + contains_bonus


def score_project(query: str, item: dict, recents: dict) -> float:
    searchable = f"{item['project_name']} {item['root_name']} {item['arg']}"
    base = 1.0 if not query else max(
        subsequence_score(query, item['project_name']),
        subsequence_score(query, searchable),
    )
    if query and base < 0:
        return -1.0
    recent_bonus = recents.get(item['arg'], 0) / 10000000000.0
    exact_bonus = 2.0 if query and query.lower() == item['project_name'].lower() else 0.0
    starts_bonus = 1.0 if query and item['project_name'].lower().startswith(query.lower()) else 0.0
    return base + exact_bonus + starts_bonus + recent_bonus


def make_project_item(item, settings):
    project_path = item['arg']
    project_name = item['project_name']
    root_name = item['root_name']
    editor_command = settings.get('editor_command', DEFAULT_SETTINGS['editor_command'])
    wf_item = {
        'uid': item['uid'],
        'title': item['title'],
        'subtitle': f"{item['subtitle']} • Enter: Editor öffnen",
        'match': item['match'],
        'arg': project_path,
        'variables': {
            'action': 'default',
            'project_path': project_path,
            'project_name': project_name,
            'root_name': root_name,
            'command': normalize_command(editor_command, project_path, root_name, project_name)
        },
        'icon': {'type': 'fileicon', 'path': project_path},
        'mods': {}
    }
    modifier_actions = settings.get('modifier_actions', {})
    for mod in MOD_KEYS:
        action = modifier_actions.get(mod)
        if not action or not action.get('command'):
            continue
        wf_item['mods'][mod] = {
            'subtitle': action.get('subtitle', f"{action.get('label', mod)} ausführen"),
            'variables': {
                'action': mod,
                'project_path': project_path,
                'project_name': project_name,
                'root_name': root_name,
                'command': normalize_command(action['command'], project_path, root_name, project_name)
            }
        }
    return wf_item


def make_config_item():
    return {
        'uid': 'workflow-config',
        'title': '⚙️ Workflow konfigurieren',
        'subtitle': 'Öffnet settings.json zum Bearbeiten der Roots, Emojis, Editor- und Modifier-Befehle',
        'arg': str(SETTINGS_FILE),
        'variables': {
            'action': 'open_settings',
            'project_path': str(SETTINGS_FILE),
            'project_name': 'settings.json',
            'root_name': 'Workflow'
        },
        'icon': {'type': 'fileicon', 'path': str(SETTINGS_FILE)}
    }


def make_reindex_item():
    return {
        'uid': 'workflow-reindex',
        'title': '🔄 Index neu aufbauen',
        'subtitle': 'Projektliste neu scannen und Cache sofort aktualisieren',
        'arg': 'reindex',
        'variables': {'action': 'reindex'}
    }


def build_items(query: str):
    settings = load_settings()
    q = query.strip()
    if q.lower() in ('config', 'settings', 'setup'):
        return [make_config_item(), make_reindex_item()]
    if q.lower() in ('reindex', 'reload', 'refresh'):
        return [make_reindex_item(), make_config_item()]

    recents = load_recents()
    projects = load_cache(settings)
    ranked = []
    for item in projects:
        score = score_project(q, item, recents)
        if score >= 0:
            ranked.append((score, item))
    ranked.sort(key=lambda pair: (-pair[0], pair[1]['project_name'].lower()))

    items = [make_config_item(), make_reindex_item()]
    items.extend(make_project_item(item, settings) for _, item in ranked[:150])

    if len(items) == 2:
        return [
            {
                'uid': 'no-results',
                'title': 'Keine Projekte gefunden',
                'subtitle': 'Prüfe deine Verzeichnisse oder tippe "code config"',
                'valid': False,
            },
            make_config_item(),
            make_reindex_item(),
        ]
    return items


def main():
    query = sys.argv[1] if len(sys.argv) > 1 else ''
    payload = {'items': build_items(query)}
    sys.stdout.write(json.dumps(payload, ensure_ascii=False))


if __name__ == '__main__':
    main()
