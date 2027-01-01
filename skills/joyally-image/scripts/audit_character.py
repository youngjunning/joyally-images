"""Legacy Image entry. Install joyally-3d alongside Image or use its script directly."""
from pathlib import Path
import runpy

_target = Path(__file__).resolve().parents[2] / 'joyally-3d' / 'scripts' / 'audit_character.py'
if not _target.is_file():
    raise FileNotFoundError('Install joyally-3d alongside joyally-image or run joyally-3d/scripts/audit_character.py directly.')
if __name__ == '__main__':
    runpy.run_path(str(_target), run_name='__main__')
else:
    globals().update({k: v for k, v in runpy.run_path(str(_target)).items() if not k.startswith('__')})
