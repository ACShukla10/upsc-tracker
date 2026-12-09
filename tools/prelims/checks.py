import json,re,collections
b=json.load(open('bank_prelims.json'))
C=[c[1] for c in b['chapters']]
strip=lambda s:re.sub(r'<[^>]+>','',s)
flags=collections.defaultdict(list)
for q in b['q']:
  tag=f"{q['id']} p{q['pg']} {C[q['c'][0]][:20]}"
  st=strip(q['q'])
  if not st:flags['empty stem'].append(tag)
  elif not re.search(r'[?:.\-_…—)”’"\']\s*$',st):flags['stem end'].append(tag+' | '+st[-50:])
  for k,o in enumerate(q['o']):
    so=strip(o)
    if not so:flags['empty option'].append(tag+' '+'abcd'[k])
    if re.search(r'\([a-d]\)',so):flags['marker in option'].append(tag+' | '+so[:60])
    if len(so)>260:flags['long option'].append(tag+' '+'abcd'[k]+' '+str(len(so)))
  # numbering in body paragraphs
  nums=[];rom=[]
  for bl in q['b']:
    if bl[0]=='p':
      m=re.match(r'^(\d+)\.\s',strip(bl[2]));
      if m:nums.append(int(m.group(1)))
      m=re.match(r'^([IVX]+)\.\s',strip(bl[2]))
      if m:rom.append(m.group(1))
      if bl[1]!=0:flags['indent'].append(tag+' | %d %s'%(bl[1],strip(bl[2])[:50]))
    elif bl[0]=='t':
      flags['table'].append(tag)
      for r in bl[2]:
        m=re.match(r'^(\d+)\.$',strip(r[0]) if r else '')
        if m:nums.append(int(m.group(1)))
  if nums and nums!=list(range(1,len(nums)+1)):flags['body numbering'].append(tag+' '+str(nums))
  if q['a'] not in ('a','b','c','d','x'):flags['answer'].append(tag)
  if not q['e']:flags['no explanation'].append(tag)
  for bl in q['e']:
    if bl[0]=='p' and bl[1]>3:flags['ex indent'].append(tag+' %d'%bl[1])
for k,v in flags.items():
  print('==',k,len(v))
  for x in v[:40]:print('  ',x)
