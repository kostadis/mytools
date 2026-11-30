"""Throwaway preservation-first pilot: model labels; Python owns every word."""
from pathlib import Path
import collections,hashlib,html,json,re,subprocess,sys,time
ROOT=Path(__file__).resolve().parent
sys.path.insert(0,str(ROOT.parents[1]))
from lib.validate_adventure import validate
from lib.check_5etools_load import node_probe,find_duplicate_ids
KINDS=['paragraph','heading','readaloud','list_item']
def inventory(markdown):
    blocks=[];pages=[]
    for page,pre in enumerate(re.finditer(r'<pre>\n(.*?)</pre>',markdown,re.S),1):
        body=html.unescape(pre[1]);pages.append({'page':page,'decoded_text':body})
        for number,m in enumerate(re.finditer(r'\S.*?(?=\n[ \t]*\n|\Z)',body,re.S),1):
            text=m[0].rstrip()
            blocks.append({'id':f'p{page:03}-b{number:03}','page':page,'start':m.start(),
                           'end':m.start()+len(text),'text':text})
    # Independently check that paragraph splitting omits no non-whitespace.
    for p in pages:
        text=''.join(b['text'] for b in blocks if b['page']==p['page'])
        assert re.sub(r'\s+','',text)==re.sub(r'\s+','',p['decoded_text'])
    return pages,blocks

def assemble(blocks,plan):
    known={b['id'] for b in blocks};groups=collections.defaultdict(list);issues=[]
    for item in plan.get('labels',[]):
        if item.get('id') not in known:issues.append({'unknown_id':item.get('id')});continue
        groups[item['id']].append(item)
    sections=[];mapping=[];counts=collections.Counter()
    # Source order determines output order, regardless of the model's order.
    for page in sorted({b['page'] for b in blocks}):
        section={'type':'section','name':f'PDF page {page}','entries':[]}
        si=len(sections);current=section['entries'];prefix=['adventureData',0,'data',si,'entries']
        for b in [v for v in blocks if v['page']==page]:
            labels=groups[b['id']]
            kind=labels[0].get('kind') if len(labels)==1 else None
            if kind not in KINDS:
                issues.append({'fallback':b['id'],'reason':'missing, duplicate or invalid label'});kind='paragraph'
            counts[kind]+=1
            index=len(current);path=prefix+[index]
            if kind=='heading':
                # A heading name is an exact source copy, never generated text.
                node={'type':'entries','name':b['text'],'entries':[]}
                section['entries'].append(node);hi=len(section['entries'])-1
                path=['adventureData',0,'data',si,'entries',hi,'name']
                current=node['entries'];prefix=['adventureData',0,'data',si,'entries',hi,'entries']
            elif kind=='readaloud':
                current.append({'type':'insetReadaloud','entries':[b['text']]});path+=['entries',0]
            elif kind=='list_item':
                current.append({'type':'list','items':[b['text']]});path+=['items',0]
            else:current.append(b['text'])
            mapping.append({**b,'kind':kind,'output_path':path})
        sections.append(section)
    source='PRESERVEPILOT';name='Temple of the Nightbringers'
    doc={'_meta':{'sources':[{'json':source,'abbreviation':source,'full':name,'authors':['M.T. Black'],'convertedBy':[]}]},
         'adventure':[{'name':name,'id':source,'source':source,'contents':[{'name':s['name'],'headers':[v['name'] for v in s['entries'] if isinstance(v,dict) and v.get('type')=='entries']} for s in sections]}],
         'adventureData':[{'id':source,'source':source,'data':sections}]}
    return doc,mapping,issues,dict(counts)

def check(doc,blocks,mapping):
    assert [m['id'] for m in mapping]==[b['id'] for b in blocks]
    paths=[]
    for b,m in zip(blocks,mapping):
        value=doc
        for part in m['output_path']:value=value[part]
        assert value==b['text'],b['id']
        paths.append(tuple(m['output_path']))
    assert len(set(paths))==len(paths)
    actual_paths=[]
    def leaves(value,path):
        if isinstance(value,str):actual_paths.append(tuple(path))
        elif isinstance(value,list):
            for i,item in enumerate(value):leaves(item,path+[i])
        elif isinstance(value,dict):
            for key in ['name','entries','items']:
                if key in value:leaves(value[key],path+[key])
    for i,section in enumerate(doc['adventureData'][0]['data']):
        leaves(section['entries'],['adventureData',0,'data',i,'entries'])
    assert actual_paths==paths, 'Unmapped, repeated or reordered content'
    assert validate(doc).ok,validate(doc).errors
    assert not find_duplicate_ids(doc)

if __name__=='__main__':
    markdown=(ROOT/'input.md').read_text();pages,blocks=inventory(markdown)
    (ROOT/'inventory.json').write_text(json.dumps({'markdown_sha256':hashlib.sha256(markdown.encode()).hexdigest(),'pages':pages,'blocks':blocks},indent=2))
    schema={'type':'object','properties':{'labels':{'type':'array','items':{'type':'object','properties':{'id':{'type':'string','enum':[b['id'] for b in blocks]},'kind':{'type':'string','enum':KINDS}},'required':['id','kind'],'additionalProperties':False}}},'required':['labels'],'additionalProperties':False}
    (ROOT/'schema.json').write_text(json.dumps(schema))
    prompt=('Classify source passages of a D&D adventure. Do not use tools. Return only the requested structured formatting plan. '
            'Return each supplied ID exactly once. Choose paragraph for ordinary prose or uncertainty; heading only for a short standalone section title; '
            'readaloud for prose clearly intended to be read to players; list_item for a passage that can be used unchanged as a list item. '
            'Do not rewrite, summarize, omit, repair or output the text. No invented headings, references or rules changes. '
            'Source order is authoritative. You have the whole document for context.\n\n'+json.dumps([{'id':b['id'],'page':b['page'],'text':b['text']} for b in blocks],ensure_ascii=False))
    (ROOT/'prompt.txt').write_text(prompt)
    started=time.monotonic()
    args=['codex','exec','--ignore-user-config','--ephemeral','--skip-git-repo-check','--sandbox','read-only',
          '--cd','/tmp','--model','gpt-5.6-terra','-c','model_reasoning_effort="low"','--json',
          '--output-schema',str(ROOT/'schema.json'),'--output-last-message',str(ROOT/'plan.json'),'-']
    print(f'Classifying {len(blocks)} passages from {len(pages)} pages',flush=True)
    with (ROOT/'events.jsonl').open('w') as out,(ROOT/'stderr.log').open('w') as err:
        result=subprocess.run(args,input=prompt,text=True,stdout=out,stderr=err,timeout=300)
    issues=[]
    try:
        if result.returncode:raise ValueError(f'CLI exit {result.returncode}')
        plan=json.loads((ROOT/'plan.json').read_text())
    except (OSError,ValueError) as e:plan={'labels':[]};issues.append({'whole_plan_fallback':str(e)})
    doc,mapping,more,counts=assemble(blocks,plan);issues+=more;check(doc,blocks,mapping)
    # Check serialized output, not just the in-memory construction.
    target=ROOT/'temple-nightbringers.json';target.write_text(json.dumps(doc,ensure_ascii=False,indent=2))
    check(json.loads(target.read_text()),blocks,mapping)
    (ROOT/'source-map.json').write_text(json.dumps(mapping,ensure_ascii=False,indent=2))
    probe=node_probe(Path('/home/kostadis/src/5e-tools-kostadis'),target)
    assert probe==[],probe
    # Deliberately corrupt model plans: missing/duplicate/unknown IDs must not lose source.
    corrupt={'labels':[{'id':blocks[0]['id'],'kind':'heading'},{'id':blocks[0]['id'],'kind':'paragraph'}, {'id':'not-a-source-id','kind':'paragraph'}]}
    fallback,fmap,fissues,_=assemble(blocks,corrupt);check(fallback,blocks,fmap)
    report={'model':'gpt-5.6-terra','reasoning_effort':'low','seconds':time.monotonic()-started,
            'cli_exit_code':result.returncode,'source_pages':len(pages),'source_passages':len(blocks),
            'verified_exact_passages':len(mapping),'labels_returned':len(plan.get('labels',[])),
            'formatting_counts':counts,'issues':issues,'real_renderer_errors':probe,
            'structure_errors':validate(doc).errors,'fault_injection_passed':True,
            'fault_injection_fallbacks':len([v for v in fissues if 'fallback' in v])}
    (ROOT/'results.json').write_text(json.dumps(report,indent=2))
    print(json.dumps(report,indent=2),flush=True)
