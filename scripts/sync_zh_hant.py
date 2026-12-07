"""Keep the Traditional Chinese (zh-Hant) files aligned with English.

Run after merging an upstream release. For every language file pair
(translations/ and miot/i18n/) it rebuilds zh-Hant.json with the exact key
structure of en.json: existing zh-Hant strings are kept, keys that English
dropped are removed, and new keys get the English text as a placeholder.
It also restores the zh-Hant entry in INTEGRATION_LANGUAGES and in
bool_trans.yaml if an upstream change removed them.

Keys that still need a translation are written to the file given with
--report (Markdown), so the workflow can open an issue for them.
Exit code is 0 even when keys are untranslated; the English fallback keeps
the integration loadable.
"""
import argparse
import json
import re
from pathlib import Path
from typing import Any

import yaml

ROOT = Path(__file__).resolve().parent.parent
COMPONENT = ROOT / 'custom_components' / 'xiaomi_home'
LANG = 'zh-Hant'
LANG_LABEL_ESCAPED = '\\u7e41\\u9ad4\\u4e2d\\u6587'
JSON_DIRS = ('translations', 'miot/i18n')


def _align(en_node: dict, zh_node: Any, path: str,
           missing: list[str]) -> dict:
    """Return zh content shaped exactly like en_node."""
    zh_node = zh_node if isinstance(zh_node, dict) else {}
    result: dict = {}
    for key, en_value in en_node.items():
        key_path = f'{path}/{key}'
        zh_value = zh_node.get(key)
        if isinstance(en_value, dict):
            result[key] = _align(en_value, zh_value, key_path, missing)
        elif isinstance(zh_value, str) and zh_value:
            result[key] = zh_value
        else:
            result[key] = en_value
            missing.append(key_path)
    return result


def sync_json(rel_dir: str, missing: list[str]) -> bool:
    """Align one zh-Hant json file with its en.json; return True if changed."""
    folder = COMPONENT / rel_dir
    en = json.loads((folder / 'en.json').read_text(encoding='utf-8'))
    zh_file = folder / f'{LANG}.json'
    old_text = zh_file.read_text(encoding='utf-8') if zh_file.exists() else ''
    zh = json.loads(old_text) if old_text else {}
    found: list[str] = []
    aligned = _align(en, zh, rel_dir, found)
    missing.extend(found)
    new_text = json.dumps(aligned, ensure_ascii=False, indent=4) + '\n'
    if new_text != old_text:
        zh_file.write_text(new_text, encoding='utf-8')
        return True
    return False


def sync_languages_const() -> bool:
    """Make sure INTEGRATION_LANGUAGES lists zh-Hant; return True if changed."""
    const_file = COMPONENT / 'miot' / 'const.py'
    text = const_file.read_text(encoding='utf-8')
    if f"'{LANG}'" in text:
        return False
    pattern = re.compile(
        r'(INTEGRATION_LANGUAGES = MappingProxyType\(\{\n(?:.*\n)*?)(\}\))')
    match = pattern.search(text)
    if not match:
        raise SystemExit('INTEGRATION_LANGUAGES block not found in const.py')
    entry = f"    '{LANG}': '{LANG_LABEL_ESCAPED}',\n"
    text = text[:match.end(1)] + entry + text[match.end(1):]
    const_file.write_text(text, encoding='utf-8')
    return True


def sync_bool_trans(missing: list[str]) -> bool:
    """Give every bool_trans entry a zh-Hant value; return True if changed."""
    bool_file = COMPONENT / 'miot' / 'specs' / 'bool_trans.yaml'
    data = yaml.safe_load(bool_file.read_text(encoding='utf-8'))
    changed = False
    for key, langs in data['translate'].items():
        if LANG not in langs and 'en' in langs:
            langs[LANG] = dict(langs['en'])
            missing.append(f'bool_trans.yaml/translate/{key}')
            changed = True
        data['translate'][key] = dict(sorted(langs.items()))
    if changed:
        bool_file.write_text(
            yaml.safe_dump(data, allow_unicode=True, sort_keys=False),
            encoding='utf-8')
    return changed


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--report', type=Path,
                        help='write untranslated keys to this Markdown file')
    args = parser.parse_args()

    missing: list[str] = []
    changed = [sync_json(rel, missing) for rel in JSON_DIRS]
    changed.append(sync_languages_const())
    changed.append(sync_bool_trans(missing))
    print(f'files changed: {sum(changed)}; untranslated keys: {len(missing)}')
    if args.report:
        lines = [f'- `{key}`' for key in missing]
        args.report.write_text('\n'.join(lines) + '\n' if lines else '',
                               encoding='utf-8')


if __name__ == '__main__':
    main()
