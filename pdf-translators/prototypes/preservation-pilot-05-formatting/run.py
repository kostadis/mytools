"""Deterministic assembly spike against saved, locally reviewed decisions."""
from pathlib import Path
import copy,html,importlib.util,json,re,subprocess,sys
ROOT=Path(__file__).resolve().parent;BASE=ROOT.parent/'preservation-pilot-01';FINE=ROOT.parent/'preservation-pilot-04-fine-boundaries'
sys.path.insert(0,str(ROOT.parents[1]))
from lib.validate_adventure import validate
from lib.check_5etools_load import PROBE_JS,find_duplicate_ids
pages=json.loads((BASE/'inventory.json').read_text())['pages'];bodies={p['page']:p['decoded_text'] for p in pages}
blocks=json.loads((FINE/'inventory.json').read_text())['fine_passages'];by_id={b['id']:b for b in blocks}
labels={x['id']:x['kind'] for x in json.loads((FINE/'plan.json').read_text())['labels']}
sections=[];events=[];fixtures={};seen=set();layout_markers=set()

def leaf(page,lo,hi,path):
    text=bodies[page][lo:hi]
    events.append({'page':page,'start':lo,'end':hi,'output_path':path,'output_start':0,'output_end':len(text)})
    return text

def emit(page,lo,hi,current,prefix,kind='paragraph'):
    index=len(current);path=prefix+[index]
    if kind=='readaloud':
        node={'type':'insetReadaloud','entries':[leaf(page,lo,hi,path+['entries',0])]};current.append(node)
    elif kind=='list_item':
        current.append({'type':'list','items':[leaf(page,lo,hi,path+['items',0])]})
    else:current.append(leaf(page,lo,hi,path))

scene_ids=[f'p009-b001-s{i:02}' for i in range(2,7)]
list_ids=['p003-b006','p003-b007','p003-b008']
for page in sorted(bodies):
    if not any(b['page']==page for b in blocks):continue
    si=len(sections);section={'type':'section','name':f'PDF page {page}','entries':[]};sections.append(section)
    current=section['entries'];prefix=['adventureData',0,'data',si,'entries']
    for b in [b for b in blocks if b['page']==page]:
        bid=b['id']
        if bid in seen:continue
        seen.add(bid)
        if bid=='p004-b002-s02':
            split=bodies[page].index('\n—',b['start'],b['end']);path=prefix+[len(current)]
            quote={'type':'quote','skipMarks':True,'entries':[leaf(page,b['start'],split,path+['entries',0]),leaf(page,split+1,b['end'],path+['entries',1])]}
            current.append(quote);fixtures['epigraph']=quote
        elif bid==scene_ids[0]:
            last=by_id[scene_ids[-1]];path=prefix+[len(current)]
            node={'type':'insetReadaloud','entries':[leaf(page,b['start'],last['end'],path+['entries',0])]}
            current.append(node);seen.update(scene_ids);fixtures['scene']=node
        elif bid==list_ids[0]:
            path=prefix+[len(current)];node={'type':'list','items':[]}
            for parent_id in list_ids:
                item=by_id[parent_id];source=bodies[page][item['start']:item['end']]
                starts=[m.start() for m in re.finditer(r'(?m)^\uf0b7',source)]
                assert starts and starts[0]==0
                for lo,hi in zip(starts,starts[1:]+[len(source)]):
                    # The newline before a new bullet is structural, not a lost character.
                    end=hi
                    while end>lo and source[end-1].isspace():end-=1
                    layout_markers.add((page,item['start']+lo))
                    content_lo=lo+1
                    while content_lo<end and source[content_lo].isspace():content_lo+=1
                    node['items'].append(leaf(page,item['start']+content_lo,item['start']+end,path+['items',len(node['items'])]))
            current.append(node);seen.update(list_ids);fixtures['list']=node
        elif bid=='p009-b001-s01':
            emit(page,b['start'],b['end'],current,prefix);fixtures['gm_surprise']=b['text']
        elif labels[bid]=='heading':
            hi=len(section['entries']);path=['adventureData',0,'data',si,'entries',hi]
            node={'type':'entries','name':leaf(page,b['start'],b['end'],path+['name']),'entries':[]}
            section['entries'].append(node);current=node['entries'];prefix=path+['entries']
        else:emit(page,b['start'],b['end'],current,prefix,labels[bid])
assert seen==set(by_id)
source='FORMATPILOT';name='Temple of the Nightbringers'
doc={'_meta':{'sources':[{'json':source,'abbreviation':source,'full':name,'authors':['M.T. Black'],'convertedBy':[]}]},
 'adventure':[{'name':name,'id':source,'source':source,'contents':[{'name':s['name'],'headers':[v['name'] for v in s['entries'] if isinstance(v,dict) and v['type']=='entries']} for s in sections]}],
 'adventureData':[{'id':source,'source':source,'data':sections}]}
# Partition every decoded page, including empty pages and all separator bytes.
ledger=[]
for page,body in bodies.items():
    at=0
    for event in sorted([e for e in events if e['page']==page],key=lambda e:e['start']):
        assert event['start']>=at
        if event['start']>at:
            gap=body[at:event['start']]
            representation='structural-boundary'
            if gap.strip():
                assert gap.count('\uf0b7')==1 and not gap.replace('\uf0b7','').strip()
                assert (page,at+gap.index('\uf0b7')) in layout_markers
                representation='renderer-list-marker'
            ledger.append({'page':page,'start':at,'end':event['start'],'separator':gap,'representation':representation})
        ledger.append(event);at=event['end']
    if at<len(body):
        gap=body[at:];assert not gap.strip(),(page,at,gap)
        ledger.append({'page':page,'start':at,'end':len(body),'separator':gap,'representation':'structural-boundary'})

def get(document,path):
    value=document
    for key in path:value=value[key]
    return value

def verify(document,ownership):
    leaves=[]
    def walk(value,path):
        if isinstance(value,str):leaves.append((tuple(path),value));return
        if isinstance(value,list):
            for i,v in enumerate(value):walk(v,path+[i])
            return
        allowed={'entries':{'type','name','entries'},'quote':{'type','entries','skipMarks'},'list':{'type','style','items'},'insetReadaloud':{'type','entries'}}
        assert isinstance(value,dict) and value.get('type') in allowed
        assert set(value)<=allowed[value['type']], 'Unmapped output field'
        for key in ['name','entries','items']:
            if key in value:walk(value[key],path+[key])
    for i,section in enumerate(document['adventureData'][0]['data']):
        assert set(section)=={'type','name','entries'}
        walk(section['entries'],['adventureData',0,'data',i,'entries'])
    rank={path:i for i,(path,_) in enumerate(leaves)};ranges={};order=[]
    for page,body in bodies.items():
        at=0;rebuilt=[]
        for e in [e for e in ownership if e['page']==page]:
            assert e['start']==at and e['end']>at
            if 'separator' in e:
                text=e['separator']
                if e['representation']=='renderer-list-marker':
                    assert text.count('\uf0b7')==1 and not text.replace('\uf0b7','').strip()
                    assert (page,e['start']+text.index('\uf0b7')) in layout_markers
                else:assert text.isspace()
            else:
                path=tuple(e['output_path']);value=get(document,e['output_path'])
                text=value[e['output_start']:e['output_end']]
                ranges.setdefault(path,[]).append((e['output_start'],e['output_end']))
                order.append((rank[path],e['output_start']))
            assert text==body[e['start']:e['end']]
            rebuilt.append(text);at=e['end']
        assert at==len(body) and ''.join(rebuilt)==body
    assert order==sorted(order) and len(set(order))==len(order)
    assert set(ranges)==set(rank)
    for path,value in leaves:
        at=0
        for lo,hi in sorted(ranges[path]):assert lo==at;at=hi
        assert at==len(value)
    assert validate(document).ok,validate(document).errors
    assert not find_duplicate_ids(document)
verify(doc,ledger)
target=ROOT/'temple-nightbringers.json';target.write_text(json.dumps(doc,ensure_ascii=False,indent=2));verify(json.loads(target.read_text()),ledger)
(ROOT/'ownership.json').write_text(json.dumps(ledger,ensure_ascii=False,indent=2))
(ROOT/'fixtures.json').write_text(json.dumps(fixtures,ensure_ascii=False,indent=2))
# Exercise the coverage contract with deliberately corrupted candidates.
mutations={}
for kind in ['separator_deleted','duplicate_output','swapped_ranges','unmapped_field']:
    damaged=copy.deepcopy(doc);audit=copy.deepcopy(ledger)
    if kind=='separator_deleted':
        e=next(e for e in audit if 'separator' in e);e['separator']=e['separator'][:-1]
    elif kind=='duplicate_output':damaged['adventureData'][0]['data'][-1]['entries'].append('duplicate source text')
    elif kind=='swapped_ranges':
        pair=[e for e in audit if 'output_path' in e][:2];pair[0]['output_path'],pair[1]['output_path']=pair[1]['output_path'],pair[0]['output_path']
    else:damaged['adventureData'][0]['data'][0]['entries'].append({'type':'entries','name':'extra','entries':[],'unmapped':'hidden prose'})
    try:verify(damaged,audit)
    except (AssertionError,KeyError,IndexError):mutations[kind]=True
    else:mutations[kind]=False
assert all(mutations.values()),mutations
# Capture real rendered HTML, not just the absence of renderer exceptions.
js=PROBE_JS[:PROBE_JS.index('const blocks =')]+'''\nconst fixtures=JSON.parse(fs.readFileSync(process.argv[4],"utf8"));
const renderer=new globalThis.Renderer();
const render=(entry)=>{const stack=[];renderer.recursiveRender(entry,stack);return stack.join("");};
console.log(JSON.stringify({chapters:doc.adventureData[0].data.map(render),fixtures:Object.fromEntries(Object.entries(fixtures).map(([k,v])=>[k,render(v)]))}));
'''
(ROOT/'render.mjs').write_text(js)
r=subprocess.run(['node',str(ROOT/'render.mjs'),'/home/kostadis/src/5e-tools-kostadis',str(target),str(ROOT/'fixtures.json')],capture_output=True,text=True,check=True)
rendered=json.loads(r.stdout);(ROOT/'rendered.json').write_text(json.dumps(rendered,ensure_ascii=False,indent=2))
from html.parser import HTMLParser
class InspectHtml(HTMLParser):
    def __init__(self,text):
        super().__init__();self.nodes=[];self.text=[];self.feed(text)
    def handle_starttag(self,tag,attrs):self.nodes.append((tag,dict(attrs)))
    def handle_data(self,data):self.text.append(data)
    def count_class(self,name):return sum(name in attrs.get('class','').split() for tag,attrs in self.nodes)
    def plain(self):return ''.join(self.text)
quote=InspectHtml(rendered['fixtures']['epigraph']);scene=InspectHtml(rendered['fixtures']['scene']);listing=InspectHtml(rendered['fixtures']['list'])
assert quote.count_class('ve-rd__quote')==1
qtext=quote.plain();assert qtext.count('—')==1 and '“' not in qtext and '”' not in qtext
assert scene.count_class('ve-rd__b-inset--readaloud')==1 or scene.count_class('ve-rd__b-inset')==1
scene_text=scene.plain();assert 'Use the stat blocks' not in scene_text and 'unmask' not in scene_text and 'surprise' not in scene_text
assert sum(tag=='li' for tag,attrs in listing.nodes)==4
# Original page-2 extraction order is untouched: the body ownership audit enforces it.
head='''<!doctype html><meta charset="utf-8"><title>Formatting pilot</title><style>body{font:17px/1.55 sans-serif;max-width:900px;margin:32px auto;padding:20px}section{border-top:1px solid #bbb;margin:24px 0;padding-top:12px}.ve-rd__b-inset{background:#eee4cf;border-left:4px solid #986d30;padding:16px}.ve-rd__quote{border-left:3px solid #888;padding-left:20px}.ve-rd__list-no-bullets{list-style:none}li{margin:8px 0}</style>'''
(ROOT/'review.html').write_text(head+'<h1>Deterministic formatting examples</h1>'+''.join('<section><h2>'+html.escape(k)+'</h2>'+v+'</section>' for k,v in rendered['fixtures'].items()))
report={'source_pages':len(bodies),'source_characters_including_whitespace':sum(map(len,bodies.values())),
 'source_spans_consumed':len(seen),'full_character_partition_verified':True,'separator_characters_accounted':sum(len(e.get('separator','')) for e in ledger),
 'mutation_tests':mutations,'structure_errors':validate(doc).errors,'rendered_html_checks':{'quote_literal_punctuation':True,'one_scene_box':True,'gm_material_outside_scene':True,'four_list_items':True},'inference_requests':0,'explicit_bullet_display_substitutions':len(layout_markers)}
(ROOT/'results.json').write_text(json.dumps(report,indent=2));print(json.dumps(report,indent=2))
