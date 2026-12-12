"""Import an old v0.1 dataset into a new empty directory, keeping originals."""
import sys
from pathlib import Path
from main import ROOT, Dataset, SPLITS
import shutil
import tempfile

def migrate(src, dest):
    if dest.exists() and any(dest.rglob('*.jpg')) or dest.exists() and any(dest.rglob('*.txt')):
        raise SystemExit('Destination already has samples. Use a fresh copy of the project.')
    if 'YangWater' not in (src/'data.yaml').read_text(encoding='utf8'):
        raise SystemExit('Expected a v0.1 dataset folder')
    with tempfile.TemporaryDirectory(dir=dest.parent) as folder:
        tmp = Path(folder)/'dataset'
        ds = Dataset(tmp)
        for split in SPLITS:
            for jpg in (src/'images'/split).glob('sv_*.jpg'):
                label = (src/'labels'/split/(jpg.stem+'.txt')).read_text().strip()
                fields = label.split()
                ident = 13
                if fields:
                    if len(fields)!=5 or not 0<=int(fields[0])<=13:
                        raise ValueError(jpg.name)
                    ident = min(int(fields[0]),12)
                    fields[0] = str(ident)
                    label = ' '.join(fields)+'\n'
                name = f'sv_{ident:02}_old'+jpg.stem[3:]
                shutil.copyfile(jpg,tmp/'images'/split/(name+'.jpg'))
                (tmp/'labels'/split/(name+'.txt')).write_text(label,encoding='ascii')
        print(ds.counts())
        shutil.copytree(tmp,dest,dirs_exist_ok=True)

if __name__=='__main__':
    migrate(Path(sys.argv[1]),ROOT/'dataset')
