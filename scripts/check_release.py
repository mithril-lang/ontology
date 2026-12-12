"""Validate the complete public git index, including file modes."""
from hashlib import sha256
from subprocess import check_output

artifact = b'ontology/dodaf-v2-02.mith'
digest = '34ce8220aec3c827e509d5f7bc8f1f8b163e533c45c58707f9ed16ecc851467f'
allowed = {artifact, b'README.md', b'LICENSE', b'AGENTS.md', b'.gitignore',
           b'.github/CODEOWNERS', b'.github/independent-actions.json',
           b'.github/INDEPENDENT_CI.md', b'.github/workflows/public.yml',
           b'scripts/check_release.py', b'scripts/check_release.test.mjs'}


def check():
    paths = set()
    for record in check_output(['git', 'ls-files', '--stage', '-z']).split(b'\0'):
        if not record:
            continue
        meta, path = record.split(b'\t', 1)
        mode, oid, stage = meta.split()
        if path not in allowed or mode != b'100644' or stage != b'0':
            raise SystemExit(f'Unexpected entry: {path!r}')
        paths.add(path)
        if path == artifact and sha256(check_output(['git', 'cat-file', 'blob', oid])).hexdigest() != digest:
            raise SystemExit('Unreviewed ontology digest')
    if paths != allowed:
        raise SystemExit(f'Missing files: {allowed - paths}')
    print('Verified reviewed Mithril ontology and public file list')


if __name__ == '__main__':
    check()
