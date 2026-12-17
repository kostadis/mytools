import base64,copy,json,sys,tempfile,threading,unittest,urllib.error,urllib.request
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'scripts'))
from build_pages import build
from common import put,read,digest,normalize_page
from read_results import collect
from serve_bundle import make_server

class BundleTests(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory();self.root=Path(self.tmp.name)
    def tearDown(self):self.tmp.cleanup()
    def make_inputs(self,count=4,grouped=False):
        cards=[];mapping={};scores=[]
        for n in range(count):
            i=f'item-{n}';card={'id':i,'t':'Choose the wording','y':'Use the proposed text in draft only.','n':'Keep the reviewed baseline.','sourcePassage':'Raw source','confirmedPassage':'Reviewed source','fullPassage':'Proposed text','guess':'approve','picks':['Keep original source passage exactly'],'pickTexts':{'Keep original source passage exactly':'Raw source'}}
            if grouped:card['reviewGroup']='first' if n<2 else 'second'
            if n==3:card.update(choiceOnly=True,guess='discuss',guessPick='Use contextual guess shown above',picks=['Use contextual guess shown above','Keep original source passage exactly'],pickTexts={'Use contextual guess shown above':'Proposed text','Keep original source passage exactly':'Raw source'})
            cards.append(card);mapping[i]={'scope':'This exact draft passage only','target':'example.md'};scores.append({'id':i,'p_approve':.99,'model':'clef','item_sha256':digest(card),'scope_sha256':digest(mapping[i])})
        spec={'title':'Fixture review','reviewId':'fixture-v1','items':cards};put(self.root/'items.json',spec);put(self.root/'map.json',mapping);put(self.root/'scores.json',scores);return spec,mapping,scores
    def create(self,count=4,grouped=False,scored=True):
        inputs=self.make_inputs(count,grouped);bundle=self.root/'bundle';manifest=build(self.root/'items.json',self.root/'map.json',bundle,self.root/'scores.json' if scored else None);return bundle,manifest,inputs
    def test_pagination_and_groups(self):
        bundle,m,_=self.create(101);self.assertEqual([len(p['items']) for p in m['pages']],[100,1]);self.assertEqual(len({i for p in m['pages'] for i in p['items']}),101);self.assertNotEqual(m['pages'][0]['reviewId'],m['pages'][1]['reviewId']);self.assertTrue((bundle/'index.html').exists())
        self.tmp.cleanup();self.setUp();_,m,_=self.create(5,True);self.assertEqual([len(p['items']) for p in m['pages']],[2,3])
    def test_option_text_is_the_click_target_and_recommended_is_marked(self):
        # The reviewer clicks the option's exact text, not a separate button, and the
        # recommended option has its own colour (GM request, 2026-12-16).
        bundle,m,_=self.create(scored=False);page=(bundle/m['pages'][0]['name']/'review.html').read_text()
        for marker in ('data-box-pick=','data-box-choice=','role="button" tabindex="0"','.full-passage.choice.recommended{','.full-passage.choice.chosen{','★ Recommended','✓ Your choice','function chooseBox(',"event.key==='Enter'"):
            self.assertIn(marker,page)
        self.assertIn("box('Approve writes this exact proposed text',proposed,{choice:'approve'})",page)
        self.assertIn("{pick:label}",page)
    def test_stale_scores_and_keep_meaning(self):
        spec,mapping,scores=self.make_inputs();mapping['item-0']['target']='other.md';put(self.root/'map.json',mapping)
        with self.assertRaisesRegex(ValueError,'scope'):build(self.root/'items.json',self.root/'map.json',self.root/'bad',self.root/'scores.json')
        spec['items'][0]['pickTexts']['Keep original source passage exactly']='wrong';put(self.root/'items.json',spec)
        with self.assertRaisesRegex(ValueError,'keep-original'):build(self.root/'items.json',self.root/'map.json',self.root/'bad2')
    def test_frozen_output_and_unscored(self):
        bundle,m,(spec,mapping,_)=self.create(scored=False);page=bundle/m['pages'][0]['name'];self.assertIn('Not scored',(page/'review.html').read_text());put(page/'decisions.json',{'sentinel':True});build(self.root/'items.json',self.root/'map.json',bundle);self.assertEqual(read(page/'decisions.json'),{'sentinel':True})
        mapping['item-0']['scope']='different scope';put(self.root/'map.json',mapping)
        with self.assertRaisesRegex(ValueError,'frozen'):build(self.root/'items.json',self.root/'map.json',bundle)
    def test_interpretation_kind_preserves_source_and_native_scope(self):
        spec,mapping,_=self.make_inputs(count=1)
        spec['reviewKind']='interpretation'
        spec['items'][0].pop('confirmedPassage')
        spec['items'][0]['fullPassage']='The draft says the regiment serves for one day.'
        put(self.root/'items.json',spec)
        bundle=self.root/'meaning-bundle'
        manifest=build(self.root/'items.json',self.root/'map.json',bundle)
        page=bundle/manifest['pages'][0]['name']
        saved=read(page/'review_items.json')
        self.assertEqual(saved['reviewKind'],'interpretation')
        self.assertEqual(saved['items'][0]['sourcePassage'],'Raw source')
        self.assertEqual(read(page/'review_map.json'),mapping)
        self.assertNotIn('confirmedPassage',saved['items'][0])
        payload={'reviewId':saved['reviewId'],'savedAt':'2026-11-21T00:00:00Z','decisions':{'item-0':'approve'}}
        normalized=normalize_page(payload,saved)
        self.assertEqual(normalized['decisions'],{'item-0':'approve'})
        self.assertEqual(saved['items'][0]['sourcePassage'],'Raw source')
    def test_unknown_review_kind_refuses(self):
        spec,_,_=self.make_inputs(count=1)
        spec['reviewKind']='unknown-mode';put(self.root/'items.json',spec)
        with self.assertRaisesRegex(ValueError,'reviewKind'):
            build(self.root/'items.json',self.root/'map.json',self.root/'bad-kind')
    def test_named_only_and_partial_collection(self):
        bundle,m,_=self.create();page=bundle/m['pages'][0]['name'];spec=read(page/'review_items.json');payload={'reviewId':spec['reviewId'],'savedAt':'2026-11-21T00:00:00Z','decisions':{'item-3':'approve'},'unmarked':['item-0','item-1','item-2']}
        with self.assertRaisesRegex(ValueError,'named pick'):normalize_page(payload,spec)
        payload.update(decisions={'item-3':'pick'},picks={'item-3':'Keep original source passage exactly'},notes={'item-1':'Unmarked note'});put(page/'decisions.json',normalize_page(payload,spec));r=collect(bundle);self.assertFalse(r['ready_for_owner_review']);self.assertEqual(r['notes']['item-1'],'Unmarked note');self.assertEqual(len(r['unmarked']),3)
        mapping=read(page/'review_map.json');mapping['item-0']['scope']='changed';put(page/'review_map.json',mapping)
        with self.assertRaisesRegex(ValueError,'Frozen'):collect(bundle)
    def test_server_save_restore_and_foreign_rejection(self):
        bundle,m,_=self.create();server=make_server(bundle,'127.0.0.1',0,'test-capability');thread=threading.Thread(target=server.serve_forever,daemon=True);thread.start();base=f'http://127.0.0.1:{server.server_port}/r/test-capability/';name=m['pages'][0]['name'];page=bundle/name;spec=read(page/'review_items.json');payload={'schemaVersion':1,'reviewId':spec['reviewId'],'savedAt':'2026-11-21T00:00:00Z','decisions':{'item-0':'reject','item-3':'pick'},'picks':{'item-3':'Keep original source passage exactly'},'notes':{'item-1':'Remember me'},'unmarked':['item-1','item-2']}
        try:
            def send(value):return urllib.request.urlopen(urllib.request.Request(base+name+'/decisions',data=json.dumps(value).encode(),method='PUT',headers={'Content-Type':'application/json'}))
            bad={**payload,'reviewId':'foreign'}
            with self.assertRaises(urllib.error.HTTPError) as error:send(bad)
            self.assertEqual(error.exception.code,422);error.exception.close();self.assertFalse((page/'decisions.json').exists())
            with send(payload) as response:self.assertEqual(response.status,200)
            with urllib.request.urlopen(base+name+'/review.html') as response:text=response.read().decode();self.assertIn('restoreReview(JSON.parse',text);self.assertIn('Remember me',text)
            self.assertEqual(len(list((page/'saved_exports').glob('*.json'))),1)
            with urllib.request.urlopen(base) as response:self.assertIn('2/4 saved',response.read().decode())
            with self.assertRaises(urllib.error.HTTPError) as missing:urllib.request.urlopen(base+'../outside.txt')
            missing.exception.close()
        finally:server.shutdown();server.server_close();thread.join()

    def test_dual_routes_share_saved_revision_and_degrade_independently(self):
        from serve_bundle import serve_routes

        bundle, manifest, _ = self.create()
        page = manifest['pages'][0]
        target = page['name'] + '/review.html'
        bindings = {'lan': '127.0.0.1', 'tailscale': '127.0.0.2'}
        opener = urllib.request.build_opener(urllib.request.ProxyHandler({}))

        def fetch(url):
            with opener.open(url) as response:
                return response.read().decode(), response.headers['ETag']

        def save(url, revision, note):
            payload = {
                'reviewId': page['reviewId'],
                'savedAt': '2026-11-21T00:00:00Z',
                'decisions': {'item-0': 'reject'},
                'notes': {'item-1': note},
                'unmarked': ['item-1', 'item-2', 'item-3'],
            }
            request = urllib.request.Request(
                url.replace('review.html', 'decisions'),
                data=json.dumps(payload).encode(), method='PUT',
                headers={'Content-Type': 'application/json', 'If-Match': revision},
            )
            with opener.open(request) as response:
                return response.headers['ETag']

        with serve_routes(bundle, bindings, 0, 'fixture-token', target) as (urls, failures):
            self.assertEqual(failures, {})
            self.assertEqual(set(urls), {'lan', 'tailscale'})
            original, revision = fetch(urls['lan'])
            self.assertEqual(fetch(urls['tailscale']), (original, revision))
            revised = save(urls['lan'], revision, 'LAN note')
            self.assertNotEqual(revised, revision)
            self.assertIn('LAN note', fetch(urls['tailscale'])[0])
            with self.assertRaises(urllib.error.HTTPError) as stale:
                save(urls['tailscale'], revision, 'Stale note')
            self.assertEqual(stale.exception.code, 409)
            stale.exception.close()
            final = save(urls['tailscale'], revised, 'Tailnet note')
            self.assertIn('Tailnet note', fetch(urls['lan'])[0])
        with serve_routes(bundle, {**bindings, 'lan': None}, 0, 'fixture-token', target) as (urls, failures):
            self.assertEqual(set(failures), {'lan'})
            html, revision = fetch(urls['tailscale'])
            self.assertEqual(revision, final)
            self.assertIn('Tailnet note', html)
        folder = bundle / page['name']
        receipt = read(folder / 'saved_receipt.json')
        self.assertEqual(read(folder / receipt['raw_export_file'])['notes'], {'item-1': 'Tailnet note'})
        self.assertEqual(collect(bundle)['notes'], {'item-1': 'Tailnet note'})


    def test_restart_materializes_the_revision_committed_by_receipt(self):
        from unittest.mock import patch
        from serve_bundle import serve_routes

        bundle, manifest, _ = self.create()
        page = manifest['pages'][0]
        target = page['name'] + '/review.html'
        folder = bundle / page['name']
        bindings = {'tailscale': '127.0.0.1'}
        current = folder / 'decisions.json'

        with serve_routes(bundle, bindings, 0, 'fixture-token', target) as (urls, failures):
            self.assertEqual(failures, {})
            url = urls['tailscale']
            with urllib.request.urlopen(url) as response:
                revision = response.headers['ETag']
            payload = {
                'reviewId': page['reviewId'], 'savedAt': '2026-11-21T00:00:00Z',
                'decisions': {'item-0': 'reject'}, 'notes': {'item-1': 'Committed note'},
                'unmarked': ['item-1', 'item-2', 'item-3'],
            }
            request = urllib.request.Request(
                url.replace('review.html', 'decisions'),
                data=json.dumps(payload).encode(), method='PUT',
                headers={'Content-Type': 'application/json', 'If-Match': revision},
            )
            import serve_bundle

            def fail_materialization(path, value):
                if path == current:
                    raise OSError('test interruption')
                serve_bundle_atomic_put(path, value)

            serve_bundle_atomic_put = serve_bundle.atomic_put
            with patch('serve_bundle.atomic_put', side_effect=fail_materialization):
                with self.assertRaises(urllib.error.HTTPError) as interrupted:
                    urllib.request.urlopen(request)
                self.assertEqual(interrupted.exception.code, 422)
                interrupted.exception.close()
        self.assertFalse(current.exists())
        self.assertTrue((folder / 'saved_receipt.json').exists())
        with self.assertRaisesRegex(ValueError, 'receipt has no decisions'):
            collect(bundle)
        with serve_routes(bundle, bindings, 0, 'fixture-token', target) as (urls, failures):
            self.assertEqual(failures, {})
            with urllib.request.urlopen(urls['tailscale']) as response:
                self.assertIn('Committed note', response.read().decode())
        self.assertEqual(collect(bundle)['notes'], {'item-1': 'Committed note'})

    def test_public_and_wildcard_bindings_are_refused(self):
        from serve_bundle import private_host

        self.assertEqual(private_host('lan', '192.168.1.147'), '192.168.1.147')
        self.assertEqual(private_host('tailscale', '100.79.20.10'), '100.79.20.10')
        for route, address in (
            ('lan', '0.0.0.0'), ('lan', '169.254.1.1'), ('lan', '8.8.8.8'),
            ('lan', '100.79.20.10'), ('tailscale', '192.168.1.147'), ('tailscale', '::'),
        ):
            with self.subTest(route=route, address=address), self.assertRaises(ValueError):
                private_host(route, address)

    def test_replay_uses_staged_blobs_and_compares_decisions_and_provenance(self):
        import subprocess
        from read_results import collect_tree
        from common import sha

        bundle, manifest, _ = self.create()
        page = bundle / manifest['pages'][0]['name']
        spec = read(page / 'review_items.json')
        payload = {
            'reviewId': spec['reviewId'], 'savedAt': '2026-11-21T00:00:00Z',
            'decisions': {'item-3': 'pick'},
            'picks': {'item-3': 'Keep original source passage exactly'},
            'notes': {'item-1': 'Keep this note'},
            'unmarked': ['item-0', 'item-1', 'item-2'],
        }
        current = page / 'decisions.json'
        put(current, normalize_page(payload, spec))
        archive = page / 'saved_exports'
        archive.mkdir()
        raw_export = archive / 'export.json'
        put(raw_export, payload)
        raw_hash = sha(raw_export)
        raw_export = raw_export.rename(archive / (raw_hash + '.json'))
        put(page / 'saved_receipt.json', {
            'raw_export_sha256': raw_hash,
            'raw_export_file': str(raw_export.relative_to(page)),
            'normalized_sha256': sha(current),
        })
        expected = collect(bundle)

        def git(*args):
            return subprocess.check_output(['git', '-C', str(self.root), *args], text=True).strip()

        git('init', '-q')
        git('add', '--', bundle.name)
        tree = git('write-tree')
        art = page / 'review.html'
        art.write_text('changed only in worktree')
        self.assertEqual(collect_tree(self.root, tree, bundle.name, expected), expected)
        git('add', '--', str(art.relative_to(self.root)))
        with self.assertRaisesRegex(ValueError, 'Frozen review artifact changed'):
            collect_tree(self.root, git('write-tree'), bundle.name, expected)
        for filename in manifest['pages'][0]['files']:
            git('read-tree', tree)
            git('update-index', '--force-remove', '--', str((page / filename).relative_to(self.root)))
            with self.subTest(missing=filename), self.assertRaisesRegex(ValueError, filename):
                collect_tree(self.root, git('write-tree'), bundle.name, expected)
        git('read-tree', tree)
        put(page / 'saved_receipt.json', {
            'raw_export_sha256': '0' * 64,
            'raw_export_file': str(raw_export.relative_to(page)),
            'normalized_sha256': sha(current),
        })
        git('add', '--', str((page / 'saved_receipt.json').relative_to(self.root)))
        with self.assertRaisesRegex(ValueError, 'receipt'):
            collect_tree(self.root, git('write-tree'), bundle.name, expected)
        git('read-tree', tree)
        put(bundle / 'runtime-state.json', {'token': 'fake-fixture-capability'})
        git('add', '--', str((bundle / 'runtime-state.json').relative_to(self.root)))
        with self.assertRaisesRegex(ValueError, 'runtime-state.json'):
            collect_tree(self.root, git('write-tree'), bundle.name, expected)
        with self.assertRaisesRegex(ValueError, 'decisions or provenance'):
            collect_tree(self.root, tree, bundle.name, {**expected, 'notes': {}})
        git('read-tree', tree)
        art.write_text('http://127.0.0.1:8765/r/' + 'fixture-token' * 3 + '/')
        manifest['pages'][0]['files']['review.html'] = sha(art)
        put(bundle / 'bundle.json', manifest)
        git('add', '--', str(art.relative_to(self.root)), str((bundle / 'bundle.json').relative_to(self.root)))
        with self.assertRaisesRegex(ValueError, 'capability URL'):
            collect_tree(self.root, git('write-tree'), bundle.name)


if __name__=='__main__':unittest.main()
