"""Locate exact R4 and Cinematic source bytes, without modifying their originals."""
from __future__ import annotations

import argparse
import hashlib
import json
import subprocess
import zipfile
from pathlib import Path

ROOT_DEFAULT = Path('/mnt/sherlock-ssd/ChainArtex-Cognition')
R4_NAME = 'ACRE_ST039_R4_MNEMOSYNE.zip'
PANEL_NAME = 'acre_st040_athena_cinematic.html'
R4_SHA = '78fa0c9dff0c2dd271009871505c3e96b64b350b8516768af1c167c654c2919b'
PANEL_SHA = 'a3d45895103aff5bfa000c26a49a6a248674a12103a06f01a7b9410e07745656'
MEMBERS = {
    'acre_st039_sophia_r4.py': '5b22f1cf9ae1a6c3f34d751cb5659c86c4a8b8b03dfb0269e93a7a42f2c70371',
    'acre_st039_r4_lab.py': '2001211f921c1c7958be02a8ee9f409d9ccdbe6585e6640e8168dc5ada15a906',
    'acre_st039_memory_r4.py': 'f011413e7c264cfb7bb6007af10f62646ced97721c5e41b20fa80166015a6938',
    'acre_st039_oracle.py': '071ece399fc788e0b949d16dbe197c511edb102c917f05d8d92355144a4b1e1f',
    'acre_st039_native.py': 'f1369a331ff948b2f959bf1f124a183af88d4fcc6131180261a1d7d2533a2364',
    'acre_st039_symbolic.py': '421d59b882102637bc46098e1450a222c318e4df63a5ec9cbfa7095976c01d40',
    'acre_st039_finance_r2.py': '2e389fb90e60dd69ac59a0a1d1811b4e9cb05cc803c0046d8ef5a390a9a6fcab',
    'acre_st039_market_r2.py': '5bb070a3efd5809753752066d4750d07c5f8bd3ac1b4409aa00c97ae1bd21ba3',
    'acre_st039_biblioteca.json': '3c2dc8bf3529972776672fb8d0aa557cbbd866a2106992128a476753a9dbaf16',
    'acre_st039_research_city_r4.html': 'bda8bf5180935ebddd225fe559ad7fe3242fe66e4f4158285340278de5226c7b',
    'data/btcusdt.csv': '2b24323efdc615c147b85b17a1d0b639e8c7f333c300a24a7e6686ccf9db9de6',
    'data/btcusdt.manifest.json': '09f870a3d7f7ea2a63c46e061ddffb7da27e856f9879a8c52a5a068c75a7266e',
    'vendor/three.min.js': '170c6789f43217c96b3170f4b42fafe135de7f7cd48497a4218f9757ee1d49fa',
    'executar_st039_r4.sh': '43883d16f1f3c7c2f4adfcf2b85f4a4ef9945572853439919e24ea661aacb1b7',
    'preparar_st039_r4.sh': 'b7c46fb98ec54a46fa327d0cf7143089329a1d9c6801cbe81be1e086769ab20b',
}


def sha(path: Path) -> str:
    h = hashlib.sha256()
    with path.open('rb') as f:
        for chunk in iter(lambda: f.read(1024 * 1024), b''):
            h.update(chunk)
    return h.hexdigest()


def downloads() -> Path:
    try:
        path = subprocess.check_output(['xdg-user-dir', 'DOWNLOAD'], text=True, timeout=3).strip()
        if path:
            return Path(path)
    except (OSError, subprocess.SubprocessError):
        pass
    return Path.home() / 'Downloads'


def locate(candidates: list[Path], expected: str) -> dict:
    inspected = []
    for p in dict.fromkeys(candidates):
        if not p.is_file():
            continue
        try:
            h = sha(p)
        except OSError as exc:
            inspected.append({'path': str(p), 'error': type(exc).__name__})
            continue
        inspected.append({'path': str(p), 'sha256': h, 'match': h == expected})
        if h == expected:
            return {'verified': True, 'path': str(p.resolve()), 'sha256': h, 'inspected': inspected}
    return {'verified': False, 'expected': expected, 'inspected': inspected,
            'candidates': [str(p) for p in candidates]}


def verify_members(path: Path) -> dict:
    with zipfile.ZipFile(path) as z:
        names = z.namelist()
        result = {}
        for name, expected in MEMBERS.items():
            matches = [n for n in names if n == name or n.endswith('/' + name)]
            if len(matches) != 1:
                result[name] = {'match': False, 'reason': 'missing_or_ambiguous'}
                continue
            h = hashlib.sha256(z.read(matches[0])).hexdigest()
            result[name] = {'match': h == expected, 'sha256': h}
    return result


def preflight(root: Path, r4_zip: Path | None = None, panel: Path | None = None,
              download_dir: Path | None = None) -> dict:
    dl = download_dir if download_dir is not None else downloads()
    installed = root / 'ACRE-ST-039-R4'
    r4 = locate([r4_zip] if r4_zip else [dl / R4_NAME, root / R4_NAME, installed / R4_NAME], R4_SHA)
    cinematic = locate([panel] if panel else [dl / PANEL_NAME, root / PANEL_NAME,
                       installed / PANEL_NAME, installed / 'acre_st039_research_city_r4.html'], PANEL_SHA)
    if r4['verified']:
        try:
            r4['members'] = verify_members(Path(r4['path']))
            r4['members_verified'] = all(v['match'] for v in r4['members'].values())
        except (OSError, zipfile.BadZipFile):
            r4['members_verified'] = False
    return {'checkpoint': 'COLONIA-20261206-ATHENA-001', 'r4': r4, 'cinematic': cinematic,
            'sources_ready': bool(r4['verified'] and r4.get('members_verified') and cinematic['verified']),
            'r4_port_ready': False, 'cinematic_live_validated': False,
            'notice': 'Source integrity does not imply that the ST040 adapter is implemented.'}


def collect(result: dict, destination: Path) -> None:
    if not result['sources_ready']:
        raise ValueError('exact sources not verified; nothing collected')
    # Recheck the bytes that will actually enter the package, avoiding TOCTOU substitution.
    r4 = Path(result['r4']['path']).read_bytes()
    panel = Path(result['cinematic']['path']).read_bytes()
    if hashlib.sha256(r4).hexdigest() != R4_SHA or hashlib.sha256(panel).hexdigest() != PANEL_SHA:
        raise ValueError('source changed after verification')
    with zipfile.ZipFile(destination, mode='x', compression=zipfile.ZIP_DEFLATED) as z:
        z.writestr(R4_NAME, r4)
        z.writestr(PANEL_NAME, panel)
        z.writestr('SHA256SUMS', f'{R4_SHA}  {R4_NAME}\n{PANEL_SHA}  {PANEL_NAME}\n')


def main() -> int:
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('--root', type=Path, default=ROOT_DEFAULT)
    p.add_argument('--r4-zip', type=Path)
    p.add_argument('--panel', type=Path)
    p.add_argument('--download-dir', type=Path)
    p.add_argument('--collect', type=Path, help='create a new ZIP with the two exact source files')
    a = p.parse_args()
    result = preflight(a.root, a.r4_zip, a.panel, a.download_dir)
    print(json.dumps(result, indent=2, ensure_ascii=False))
    if not result['sources_ready']:
        return 2
    if a.collect:
        collect(result, a.collect)
        print(f'Pacote de fontes: {a.collect.resolve()}')
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
