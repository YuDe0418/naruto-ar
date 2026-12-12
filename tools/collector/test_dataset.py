import base64
import tempfile
import unittest
from pathlib import Path
from main import Dataset, ROOT, annotation, dimensions


class CaptureTest(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.root = Path(folder.name)
        self.ds = Dataset(self.root)
        raw = (ROOT / 'ui' / 'seals.jpeg').read_bytes()
        self.assertEqual(dimensions(raw), (706, 1536))
        self.image = base64.b64encode(raw).decode()

    def test_box(self):
        self.assertEqual(annotation(2, [.1,.1,.4,.6]),
                         '2 0.25000000 0.35000000 0.30000000 0.50000000\n')

    def test_invalid(self):
        for box in ([0,0,2,2],[.5,.5,.25,.2],[0,0,.001,.7],None):
            with self.assertRaises(ValueError):
                annotation(1, box)

    def test_group_and_background(self):
        for label in range(-1,13):
            frame = dict(image=self.image,box=None if label<0 else [.1,.2,.7,.8])
            self.ds.save(dict(split='val',label=label,frames=[frame]))
        self.assertEqual(self.ds.counts()['val'],[1]*14)
        self.assertEqual(sum(self.ds.counts()['train']),0)
        for f in (self.root/'images/val').glob('*.jpg'):
            ident = int(f.name.split('_')[1])
            line = (self.root/'labels/val'/(f.stem+'.txt')).read_text()
            self.assertEqual(line.split()[:1], [] if ident==13 else [str(ident)])

    def test_reject_entire_invalid_batch(self):
        first = dict(image=self.image,box=[.1,.1,.9,.9])
        with self.assertRaises(ValueError):
            self.ds.save(dict(split='train',label=0,frames=[first,dict(image='AAAA')]))
        self.assertFalse(list(self.root.rglob('*.jpg')))
        self.assertFalse(list(self.root.rglob('*.txt')))

if __name__=='__main__':
    unittest.main()
