import json,re,collections,html
exec(open('parse.py').read().split("bank = {'subjects'")[0])
b=json.load(open('bank_prelims_raw.json'))
def toks(s):
  s=html.unescape(re.sub(r'<[^>]+>',' ',s))
  return [t for t in re.split(r'\s+',s) if t]
def flat(blocks):
  out=[]
  for bl in blocks:
    if bl[0]=='p':out.append(bl[2])
    elif bl[0]=='t':
      for r in bl[2]:out+=r
  return ' '.join(out)
skip=re.compile(r'^(\d+\.?|\.|\(?20\d\d\)?\.?|\(?[a-dA-DxX]\)?|\[?20\d\d\]?|.*20\d\d.*[\])]|\(?Prelims-20\d\d\)?|Answer:?(\([a-dxX]\))?|Correct|\(Pre18|Set-D\)|-|I\]|\[asked|in|UPSC-|Prelims-2017\]|\(Asked|UPSC-Pre-2016\)|:|\(c|\))$')
bad=0
for ci,ch in enumerate(chapters):
  for kind,pages in (('Q',ch['qpages']),('E',ch['epages'])):
    pdf=collections.Counter()
    for l in column_stream(pages):
      for w in l.words:
        t=w['text']
        if 'Wingdings' in w['fontname']:t={'y':'•'}.get(t,t)
        t=re.sub(r'(?<=\S)(\([a-d]\))',r' \1',t)
        for x in toks(esc(t)):pdf[x]+=1
    par=collections.Counter()
    for q in b['q']:
      if q['ch']!=ci:continue
      if kind=='Q':s=q['q']+' '+flat(q['body'])+' '+' '.join(q['o'])
      else:s=flat(q['ex'])
      for x in toks(s):par[x]+=1
    # normalise known substitutions
    for a,c in (('Indi(a)','India.'),):
      if pdf[a]:pdf[c]+=pdf.pop(a)
    d1={k:v for k,v in (pdf-par).items() if not skip.match(k)}
    d2={k:v for k,v in (par-pdf).items() if not skip.match(k)}
    if d1 or d2:
      bad+=1;print(ci,kind,ch['title'][:30],'missing:',dict(list(d1.items())[:8]),'extra:',dict(list(d2.items())[:8]))
print('chapters with differences',bad)
