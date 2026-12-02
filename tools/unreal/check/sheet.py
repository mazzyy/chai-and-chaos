import sys,glob,os
from PIL import Image
d=sys.argv[1]
for f in glob.glob(d+'/*.png'): Image.open(f).convert('RGB').save(f[:-4]+'.jpg',quality=90)
n=sys.argv[2:]
o=Image.new('RGB',(1600,450*((len(n)+1)//2)))
for i,x in enumerate(n): o.paste(Image.open(f'{d}/{x}.jpg').resize((800,450)),((i%2)*800,(i//2)*450))
o.save(d+'/sheet.jpg',quality=88)
