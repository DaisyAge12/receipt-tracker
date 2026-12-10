import sys
sys.path.insert(0, 'app')
from ocr import quality
bad='a\nr\nate ° 29114\nPay A oe\nns , ‘ a\nmay, | fs Oo ge Wis 2 aX}'
good='PAMA SUPERMARKET LTD\nSUNSHINE CRIX MILD CHILLI 0,89 E\nAMOUNT EUR\n9,46'
assert quality(good) > quality(bad)
print('quality smoke test passed', quality(good), quality(bad))
